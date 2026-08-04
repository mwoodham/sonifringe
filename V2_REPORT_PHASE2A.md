# V2 Phase 2a Report — Analysis Worker Thread + Frame-Pipeline Extraction

Branch: `v2/analysis-worker`, created **from `main`** — `v2/feature-bus` had
already been merged (fast-forwarded; both pointed at `4b57cdf` when this
session started). Nothing was committed to `main` directly; the orchestrator's
uncommitted doc edits (SONIFICATION_GUIDE.md, TODO.md, the Phase 2a brief)
were carried onto this branch and committed here (`c090975`). Phase 2a
implementation commit: `da8b04a`. Not merged.

Note: the project folder moved during this session (parent renamed
"Patterns of the Invisible" → "Between Paths"); the repo is now at
`…/Projects/Between Paths/!Interferesense-Performance`.

## What changed, file by file

### `sonifringe/pipeline.py` (new)

- **`FramePipeline`** — the per-frame path previously inlined in
  `app.py:_update_pattern`, verbatim in logic: source selection (camera /
  simulator / blend with resize), smoothed line-position + line extraction,
  pre-tonal contrast-line construction, analyzer-list run, merged publish
  to the FeatureBus. Qt-free; owns the analyzer list; `camera` may be
  `None` (headless tests).
  - UI configuration happens via plain scalar attribute writes
    (`source_blend`, `line_pos_target`, generator parameters) — the
    codebase's existing cross-thread convention, now documented in the
    module docstring.
  - **`configure(fn)`** runs structural mutations (anything that swaps
    arrays: FFT size, window type, generator resolution) under the same
    lock the worker holds while analyzing, closing a race that did not
    exist when everything shared the UI thread.
  - Also stores a **display holder** (`get_display()`): latest processed
    pattern, line, line position, camera-active flag — arrays are fresh
    per frame and never mutated after handoff, so the UI reads them
    without copies.
  - Publishes staleness/perf metadata with every feature set:
    `meta.seq` (monotonic counter), `meta.time` (`time.monotonic()`),
    `meta.pipeline_fps`, `meta.pipeline_ms` (both EMA-smoothed).
- **`AnalysisWorker`** — daemon `threading.Thread` driving
  `pipeline.process(cam_frame)` at a target rate (default 60 Hz) with
  absolute-deadline pacing (per-iteration sleeps accumulated timer slop and
  measured ~51 fps; deadline pacing holds 60.3 fps). Camera frames are
  fetched latest-wins — `camera.get_frame()` returns the capture thread's
  newest buffer, so stale frames are dropped, never queued, matching the
  old QTimer's effective semantics. A per-frame `try/except` prints and
  skips rather than killing the analysis stream mid-performance.
  `stop()` signals and joins (used in `closeEvent`).

### `sonifringe/app.py`

- `__init__` constructs `FramePipeline` (sharing the engine's FeatureBus)
  and `AnalysisWorker`; the worker starts after `_load_session()` so
  restored slider values apply first.
- **`_update_pattern` → `_update_displays`**: the 16 ms QTimer no longer
  analyzes anything. It only: runs preset interpolation and the phase
  animation (scalar writes the worker picks up), updates the camera status
  label, renders the pipeline's display holder (pattern display, line
  overlay position, line profile), and reads **one bus snapshot** for the
  FFT display, info labels, fringe-peak overlay, and analysis terminal.
  The UI therefore renders exactly the values the audio hears — one
  analysis, two consumers.
- Analyzer/generator structural mutations routed through
  `pipeline.configure()`: FFT size, window type, generator resolution.
  Peak prominence stays a plain scalar write (documented convention).
- `_on_blend_changed` mirrors to `pipeline.source_blend` (app keeps a
  UI-side copy for the status bar); `_on_line_position_changed` writes
  `pipeline.line_pos_target`. Session save/load is unaffected (it goes
  through the sliders, whose callbacks do the mirroring).
- Status bar: "Video: N fps" → **"Analysis: N fps (X.Xms)"**, fed from
  `meta.pipeline_fps` / `meta.pipeline_ms`. (The analysis-terminal widget
  has a fixed 5-metric painter; wiring fps in was not trivial, so per the
  brief it is published only. The status bar covers visibility.)
- `closeEvent` stops the worker first (before the camera it reads from).

### `sonifringe/audio/engine.py`

- New **optional, default-OFF stale-feature gate**: `stale_gate_enabled`
  (False), `stale_gate_threshold` (0.5 s), setters
  `set_stale_gate_enabled` / `set_stale_gate_threshold`. When enabled, the
  gate target goes to 0 if `meta.time` is missing or older than the
  threshold — installation-mode insurance: dead camera ⇒ silence, not a
  frozen drone. No UI yet, per the brief.
- Minimal callback change to support it: `data = self.get_data()` became
  `features = self.feature_bus.snapshot(); data = features_to_legacy(features)`
  (identical result, same single lock acquisition), plus the `is_stale`
  condition folded into the existing gate-target expression. With the gate
  disabled (default) the computed values are bit-identical to before.
  Nothing else in the callback, and no synth DSP, was touched.

### `scripts/smoke_test.py`

- New worker-mode section: a `FakeCamera` serving precomputed drifting
  fringe frames feeds the **real** `FramePipeline` + `AnalysisWorker` for
  ~2 s at `source_blend = 1.0`, while the test consumes live snapshots at
  audio-buffer rate through `features_to_legacy` → `mixer.process()`.
  Asserts increasing `meta.seq`, sane `meta.pipeline_fps` and
  `meta.pipeline_ms`, fresh `meta.time`, finite non-silent audio, clean
  worker shutdown, and full feature coverage. All Phase 1 checks unchanged.

## Threading model

```
Camera capture thread        AnalysisWorker thread             Audio callback thread
---------------------        ---------------------             ---------------------
grabs frames, applies        60 Hz deadline-paced loop:        reads FeatureBus.snapshot()
corrections, overwrites      newest frame (latest-wins)          -> legacy dict -> mixer
latest-frame buffer            -> FramePipeline.process()        -> gates (+ optional
(existing, unchanged)             blend/line/analyzers               stale check)
                                  -> FeatureBus.publish()
                                  -> display holder

UI thread (Qt)                                   MIDI thread (existing, unchanged)
--------------                                   ---------------------------------
16 ms QTimer _update_displays:                   10 ms poll -> parameter setters
  FeatureBus.snapshot() -> FFT display,            (scalar writes, as before)
    labels, overlay, terminal
  pipeline.get_display() -> pattern/line views
slider callbacks -> scalar writes to pipeline/
  generator/analyzer; structural changes via
  pipeline.configure() (locks against analyze)
closeEvent -> worker.stop() first
```

Widgets are touched only by the UI thread. The worker communicates solely
through the FeatureBus and the display holder. No cross-thread Qt signals
carry arrays.

## Verification

**Smoke test** (`python scripts/smoke_test.py`) — all 16 checks pass:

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

Worker mode (FramePipeline + AnalysisWorker thread, ~2 s):
  [ok  ] worker stopped cleanly
  [ok  ] meta.seq increasing  (seq 19 -> 123)
  [ok  ] meta.pipeline_fps sane (20-80)  (60.3 fps)
  [ok  ] meta.pipeline_ms sane (0-16 ms)  (0.62 ms)
  [ok  ] meta.time fresh while running  (age = 10 ms)
  [ok  ] worker-fed audio finite
  [ok  ] worker-fed audio non-silent (RMS > 1e-4)  (RMS = 0.2524)
  [ok  ] worker publishes all documented features  (17 features incl. meta.*)

RESULT: PASS (all checks passed)
```

**UI-stall test (the point of the phase).** I could not physically drag a
slider in this environment, so I ran something strictly harsher: the real
`SoniFringeWindow` (offscreen Qt platform), with the UI thread **completely
frozen for 2 s** mid-run (`time.sleep` in a timer callback — worse than any
slider drag, which still services the event loop), while a side thread
sampled the bus:

```
analysis rate before UI stall: 43.6 features/s
analysis rate DURING 2s UI-thread freeze: 53.5 features/s
analysis rate after stall: 45.9 features/s
meta.pipeline_fps reported during stall: min=49.4 max=55.4
PASS: analysis held full rate while the UI thread was frozen
```

The pre-Phase-2a architecture would have produced **0 features/s** during
that window. (Analysis actually ran slightly *faster* during the freeze —
less GIL contention from the UI. The ~44–54 fps figures in this harness
reflect the full-resolution simulator `generate()` plus the sampler
thread's overhead; the smoke test's lighter frames hold 60.3 fps.)

**Stale-gate check (headless, driving `_audio_callback` directly):**

```
stale gate OFF (default): stale features still sound, RMS=0.0359 -> behavior preserved
stale gate ON + 0.7s-old features: muted, RMS=0.000013
stale gate ON + fresh features: reopened, RMS=0.1003
```

**Live launch:** `python -m sonifringe` ran windowed for 12 s with no
errors (only the usual benign Qt font notice) and was terminated. Audio
output requires clicking "Start Audio", so a full ears-on pass (speakers +
camera + actual slider dragging while listening) is still recommended
before the performance.

## Deviations from the brief

1. **Worker targets 60 Hz, not the camera rate (30 fps).** The brief says
   "target the camera rate", but the old QTimer analyzed at ~60 Hz
   regardless of source, and two things are tuned against that call rate:
   the analyzer's per-call smoothing coefficients and the motion detector
   (at 60 Hz each camera frame is seen twice, making every other motion
   sample ~0). Halving the rate would change smoothing feel and roughly
   double average motion values — an audible behavior change, which rule 2
   forbids. `target_fps` is a plain attribute if the orchestrator wants to
   revisit this in Phase 2b.
2. **Line-position smoothing is now time-based** (`tau ≈ 0.102 s`, derived
   from the old 0.15-per-16ms-frame factor). At the old fixed rate this is
   identical; it exists so the glide no longer silently depends on loop
   rate. Same-feel, listed for completeness.
3. **Features are now published even when the audio engine is stopped.**
   Previously `app.py` only pushed data while `engine.running`; now the UI
   itself consumes the bus, so the worker always publishes. Audio behavior
   is unchanged (the callback only exists while running); cost is one
   publish per frame regardless of audio state.
4. **The audio callback was minimally edited** despite ground rule 3,
   because task 4's stale gate lives in the gate logic by definition: two
   lines to take the snapshot before legacy conversion, one condition added
   to the gate-target expression. Disabled (the default), the computation
   is value-identical to before; the DSP path is untouched.
5. **`meta.pipeline_fps` is shown in the status bar, not the analysis
   terminal** — the terminal is a fixed-layout custom painter, so wiring it
   in was not "trivial" per the brief's own criterion; the features are
   published for any future consumer.
6. **Slider-drag verification was simulated** (2 s full UI freeze,
   offscreen) rather than performed by hand — see Verification; a manual
   drag test with audio running is recommended and takes seconds.

## Risks / notes for Phase 2b

- **GIL, not threads, is the real 2D ceiling.** The worker removes the
  UI-starvation problem, but heavy numpy-free Python in future analyzers
  still shares the GIL with the audio callback's Python portions.
  Numpy/OpenCV kernels release the GIL, so polar FFT / optical flow via
  vectorized calls should be fine; avoid long pure-Python loops in
  analyzers.
- **Generator cost dominates pipeline_ms** at full resolution (~10–15 ms
  of the frame budget in simulator mode); analysis itself is ~0.6 ms. If
  Phase 2b adds heavy analyzers, consider decimating the *simulator*
  render, not the analyzers.
- **`configure()` vs. long analyzers:** today the config lock is held
  ~1 ms per frame. Once 2D analyzers take tens of ms, a UI `configure()`
  call could block visibly; Phase 2b's analyzer registry should probably
  move to a command queue drained between frames.
- **Two mirrors of `source_blend`** (app attribute for the status bar,
  pipeline attribute for the worker) is mild duplication; fine now, worth
  collapsing when the mapping layer gives controls a proper home.
- **Stale gate has no UI.** It's setters-only by design. If it should be
  armed for the performance/installation, it needs either a checkbox or a
  session/preset flag — decide in Phase 2b.
- **`meta.*` names are now load-bearing** (engine reads `meta.time`;
  status bar reads `meta.pipeline_fps/_ms`). Any Phase 2b renaming of the
  meta namespace must update both consumers.
