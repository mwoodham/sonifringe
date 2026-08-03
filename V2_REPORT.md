# V2 Phase 1 Report — Feature Bus Refactor

Branch: `v2/feature-bus` (created from `main` after committing the in-progress
working tree to `main` as `9d0ec02 "WIP: live performance work in progress
(pre-v2 snapshot)"` — nothing was discarded or stashed, per ground rule 1).
Phase 1 commit: `5dda164`. Not merged to `main`.

## What changed, file by file

### `sonifringe/analysis/features.py` (new)
- **`FeatureBus`** — thread-safe named-feature store. `publish(dict)` merges
  under a lock and deep-copies numpy arrays *on the publish (video-thread)
  side*; array copies happen outside the lock so lock hold time stays tiny.
  `snapshot()` is a shallow dict copy — cheap enough for the audio callback,
  because published arrays are treated as immutable after publish. Also
  `get(name, default)` and `clear()` conveniences.
- **`features_to_legacy(features)`** — assembles the legacy
  `{'fft', 'line', 'motion'}` dict from a snapshot, with the same fallback
  defaults the old `AudioEngine.set_fft_data` used (spacing 30.0, contrast
  0.5, etc.). `'fft'` is `None` until FFT features exist, matching the
  pre-refactor "no data yet" state that the audio callback checks for.
- The feature-name schema is documented in the module docstring (see below).

### `sonifringe/analysis/analyzers.py` (new)
- **`Analyzer`** — minimal base class: `analyze(frame, line, context) -> dict`
  of namespaced features. `frame` may be `None` for line-only analyzers;
  `context` is an extensible dict (currently carries the pre-tonal
  `contrast_line`). Optional `reset()` for clearing temporal state.
- **`LineProfileAnalyzer`** — wraps (composes, does not replace) the existing
  `FFTAnalyzer` and absorbs the frame-to-frame motion computation that
  previously lived inline in `app.py` (`mean(|line - prev_line|) / 255`,
  identical math). Emits today's analysis values under the new feature names.
  It accepts an externally-owned `FFTAnalyzer` so the UI controls (FFT size,
  window type, peak prominence) keep operating on the same object.

### `sonifringe/analysis/__init__.py`
- Exports `FeatureBus`, `features_to_legacy`, `Analyzer`,
  `LineProfileAnalyzer` alongside the existing `FFTAnalyzer`.

### `sonifringe/audio/engine.py`
- `AudioEngine` now holds `self.feature_bus = FeatureBus()`, replacing the
  private `_lock`/`_fft_data`/`_line_data`/`_motion_data` trio.
- **New:** `publish_features(features)` (video-thread entry point) and
  `get_features()` (raw snapshot, for future feature-aware consumers).
- **Compat shims kept:** `set_fft_data`/`set_line_data`/`set_motion_data`
  still exist and now translate to namespaced feature publishes. They accept
  exactly the same inputs as before (e.g. `set_fft_data` takes the full
  `FFTAnalyzer` result and derives `fringe.num_peaks` from `fringe_peaks`).
- `get_data()` returns the identical legacy `{'fft','line','motion'}` shape
  via `features_to_legacy(bus.snapshot())`, so the audio callback, the
  signal/fringe gates (`fft['contrast']`, `fft['num_peaks']`) and
  `mixer.process(data, ...)` are untouched.
- `_audio_callback` itself is **unchanged**. Callback-side cost: one shallow
  dict copy + assembling one small dict per callback (~23/s); no array
  copies, no new locking beyond the bus's single short-held lock
  (previously an equivalent single lock was also taken per callback).

### `sonifringe/audio/mixer.py`
- `Mixer.update(data)` and `Mixer.process(...)` unchanged in signature and
  dispatch. Added the optional `update_features(features)` entry point,
  which delegates to `update(features_to_legacy(features))` — no separate
  code path.
- No synth DSP was touched (`additive.py`, `waveform.py`, `fm.py`,
  `motion.py` have zero changes).

### `sonifringe/app.py`
- `__init__`: keeps `self.analyzer = FFTAnalyzer(fft_size=512)` (the UI
  callbacks for FFT size/window/prominence still point at it) and adds
  `self.analyzers = [LineProfileAnalyzer(self.analyzer)]`. Removed the
  now-unused `self._prev_line` motion state.
- Video path (`_update_pattern`): instead of calling the FFT analyzer,
  computing motion inline, and pushing three separate `set_*` calls, it now
  runs the analyzer *list*, merges their feature dicts, and publishes the
  merged output once via `engine.publish_features(features)` (still guarded
  by `audio_engine.running`, as before). The UI display updates (FFT
  spectrum, labels, fringe-peak overlay, analysis terminal) read the same
  values from the namespaced features.

### `scripts/smoke_test.py` (new)
- Headless acceptance test — no camera, no audio device, no Qt. Details under
  "Verification".

## Feature-name schema

Flat strings, `<namespace>.<name>` (documented in `features.py`):

| Feature | Meaning |
|---|---|
| `line.profile` | 1D intensity array of the sampled line |
| `fft.magnitudes` | normalized FFT magnitude spectrum (0–1) |
| `fft.phases` | FFT phase spectrum |
| `fft.frequencies` | normalized frequency bins (0 to 0.5) |
| `fft.dominant_bin` | index of the dominant (non-DC) bin |
| `fft.dominant_freq_norm` | normalized frequency of that bin |
| `fft.spectral_centroid` | magnitude-weighted average frequency |
| `fringe.spacing` | fringe spacing in pixels (smoothed) |
| `fringe.contrast` | Michelson contrast 0–1 (smoothed) |
| `fringe.peaks` | detected peak positions (pixel indices) |
| `fringe.num_peaks` | number of detected fringe peaks |
| `fringe.visibility` | spectral fringe purity 0–1 (smoothed) |
| `motion.amount` | mean frame-to-frame line change, 0–1 |

Phase 2 analyzers get their own namespaces (`polar.*`, `flow.*`,
`zernike.*`) without touching existing consumers. Legacy naming notes:
`fft.dominant_bin` corresponds to the old dict's `dominant_freq` (a bin
index), and `fringe.peaks`/`fringe.num_peaks` split the old
`fringe_peaks` array and the engine-derived `num_peaks` count.

## Verification

**Smoke test** (`python scripts/smoke_test.py`) — exercises
LineProfileAnalyzer → FeatureBus → `features_to_legacy` → `Mixer.process()`
for 20 × 2048-sample buffers at 48 kHz, with a phase-drifting sinusoidal
fringe frame (period 40 px + noise) and a fringe-less flat frame:

```
== SoniFringe v2 smoke test ==

Pipeline: LineProfileAnalyzer -> FeatureBus -> Mixer.process() (20 x 2048 samples @ 48000 Hz)

Fringe frame (sinusoid, period 40 px + noise):
  [ok  ] all buffers finite
  [ok  ] output non-silent (steady-state RMS > 1e-4)  (RMS = 0.2250)
  [ok  ] all documented feature names published  (13 features)
  [ok  ] fringe.num_peaks >= 2  (num_peaks = 33)
  [ok  ] 0 < fringe.contrast <= 1  (contrast = 0.767)
  [ok  ] fringe.spacing near known period  (spacing = 39.6 px (true period 40 px))
  [ok  ] motion.amount registered (> 0)  (motion = 0.0393)

Flat frame (no fringes, brightness + noise):
  [ok  ] fringe.num_peaks < 2 (fringe gate would close)  (num_peaks = 1)

RESULT: PASS (all checks passed)
```

(33 detected peaks ≈ 1280 px / 40 px period; measured spacing 39.6 px
recovers the known spatial frequency.)

**App launch** — `python -m sonifringe` was launched and ran for 12 seconds
without errors (only a benign Qt font-alias notice), then was terminated.
The ~60 fps analysis loop ran the new analyzer→publish path live. Audio
output was **not** started during that run because it requires clicking the
"Start Audio" button in the UI; instead, the audio-callback path was
verified headlessly by driving `AudioEngine._audio_callback` directly:
empty bus → silent output (fft=None handled as before); after publishing
fringe features → finite, non-silent output with the gate open; and the
legacy `set_fft_data`/`set_line_data`/`set_motion_data` shims round-trip
through `get_data()` with the exact legacy dict shape and values.
A full interactive audio pass (speakers + camera) is recommended before the
performance, but no code the callback executes per-buffer changed.

## Deviations from the brief

1. **Analyzer classes live in `analysis/analyzers.py`, not `features.py`.**
   The brief specified `features.py` for the FeatureBus but no file for the
   analyzer abstraction; a separate module keeps the bus dependency-free
   (analyzers pull in `FFTAnalyzer`/scipy) and gives Phase 2 analyzers an
   obvious home.
2. **The video path publishes via `engine.publish_features()` rather than
   the `set_*` shims.** This is what task 2 asks for ("publishes their
   merged output to the bus"); the shims are kept fully functional (task 3)
   and verified, but are no longer called by `app.py`. One merged publish
   per frame also makes the fft/line/motion update atomic (previously three
   separate lock acquisitions per frame, so a callback could see a fresh
   FFT with a stale line — a strictly smaller tear window now).
3. **Extra feature names beyond the brief's example list**
   (`fft.frequencies`, `fft.dominant_bin`, `fft.dominant_freq_norm`,
   `fft.spectral_centroid`, `fringe.peaks`). Needed so the UI labels,
   fringe-peak overlay and the legacy fft dict can be fed entirely from
   features; the brief's list was explicitly non-exhaustive ("…").
4. **`get_data()` reassembles the legacy fft sub-dict per callback** instead
   of returning a stored reference. Values are identical; the cost is one
   small dict of scalars + two array references ~23×/s, with no array
   copying or extra locking on the audio thread (rule 3 respected).

## Open questions / risks for Phase 2

- **Feature staleness/timestamps.** The bus merges forever; nothing marks a
  feature as stale if its analyzer stops running (e.g. switching analyzer
  sets mid-performance). Phase 2 likely wants per-publish timestamps or
  generation counters, plus a policy for `clear()` on source/analyzer
  changes.
- **Frame-rate vs. analyzer cost.** The analyzer list runs on the UI/video
  timer (~60 fps). 2D analyzers (polar FFT, Zernike, optical flow) are much
  heavier than a 512-point line FFT — they'll need decimation (run every Nth
  frame), their own worker thread, or async publishing so the UI loop
  doesn't stall.
- **Full-frame access.** `analyze(frame, ...)` currently receives the
  blended display pattern. 2D analyzers may want the pre-tonal camera frame
  (as the contrast measurement does) — the `context` dict is the intended
  carrier, but which frame variants to pass (and their copy cost at 60 fps)
  needs deciding.
- **`fringe.peaks` array growth.** Arrays on the bus are copied every
  publish; fine at today's sizes (≤512 floats), but 2D features (flow
  fields, phase maps) will make publish-side copying nontrivial —
  may need double-buffering instead of per-publish copies.
- **Routing layer shape.** The mixer still consumes the legacy dict via
  `features_to_legacy`. The Phase 2 feature→parameter mapping layer should
  eventually replace that adapter as the only consumer of legacy names —
  worth deciding then whether synth `update()` signatures migrate to
  feature dicts or stay behind the mapping layer.
- **Presets/MIDI unaffected for now** — no preset or MIDI code paths touch
  the bus; if Phase 2 makes analyzer selection performable (MIDI-switchable
  analyzer sets), preset schema versioning will need to cover it.
