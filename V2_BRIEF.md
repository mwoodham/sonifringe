# SoniFringe v2 — Coding Session Brief

## Phase 1: Feature Bus refactor

You are working on SoniFringe, a real-time interferometer sonification app (camera → fringe analysis → 4-synth audio engine; see CLAUDE.md for architecture). This brief was prepared in a separate planning session; follow it as written and record everything in a report (see "Deliverable" below).

### Goal

Prepare the codebase for v2's full-2D analysis modes (polar 2D FFT, optical flow, Zernike wavefront decomposition — see TODO.md) by generalizing the rigid analysis→audio data plumbing into an extensible **feature bus** with **pluggable analyzers**. Phase 1 is a *behavior-preserving refactor only* — no new analysis, no DSP changes.

### Ground rules (non-negotiable)

1. **Work on a new branch `v2/feature-bus`** created from `main`. Commit the currently-uncommitted working tree to `main` first if needed to get a clean base — do NOT discard or stash-drop any existing modifications; they are live performance work. If unsure how to handle the dirty tree safely, commit everything to `main` as a WIP commit before branching.
2. **The app must behave identically after the refactor.** Same sound, same UI, same MIDI mappings, same presets. There is a live performance in a few days; `main` must remain runnable at all times.
3. **Keep the audio callback light.** No new allocation-heavy or lock-heavy work in `AudioEngine._audio_callback`. Copy data on the video-thread (publish) side, not the audio-thread (snapshot) side.
4. **Don't rewrite synth DSP.** The four synths' `generate()` internals are tuned and click-free (per-sample ramps etc.) — leave them alone.

### Current data flow (read these files first)

- `sonifringe/capture/camera.py` — threaded capture.
- `sonifringe/analysis/fft.py` — `FFTAnalyzer.analyze(line)` returns a dict (magnitudes, phases, fringe_spacing, contrast, fringe_peaks, fringe_visibility, …).
- `sonifringe/app.py` (2500+ lines) — wiring: the video path computes the line profile, calls the analyzer, then pushes results into the engine via `engine.set_fft_data(...)`, `engine.set_line_data(...)`, `engine.set_motion_data(...)`.
- `sonifringe/audio/engine.py` — `AudioEngine` holds `_fft_data/_line_data/_motion_data` under a lock; `get_data()` returns `{'fft': ..., 'line': ..., 'motion': ...}`; the audio callback passes that dict to `mixer.process(data, frames, sample_rate)`. The callback also reads `fft['contrast']` and `fft['num_peaks']` for the signal/fringe gates.
- `sonifringe/audio/mixer.py` — `Mixer.update(data)` dispatches to the four synths with fixed per-synth signatures.

### Tasks

1. **`sonifringe/analysis/features.py` — FeatureBus.**
   - Thread-safe store of named features. `publish(dict)` merges under a lock, deep-copying numpy arrays at publish time; `snapshot()` returns a dict copy cheap enough for the audio callback (shallow copy of the dict; arrays were already copied on publish and are treated as immutable after publish).
   - Feature names are flat strings. Adopt a namespaced convention and document it in the module docstring, e.g. `'line.profile'`, `'fft.magnitudes'`, `'fft.phases'`, `'fringe.spacing'`, `'fringe.contrast'`, `'fringe.num_peaks'`, `'fringe.visibility'`, `'motion.amount'`.

2. **Analyzer abstraction.**
   - Define a minimal base class/protocol: `analyze(frame, line, context) -> dict` of features (frame may be None for line-only analyzers; `context` is a dict for anything extra, extensible later).
   - Wrap the existing `FFTAnalyzer` + motion computation as `LineProfileAnalyzer`, producing today's values under the new feature names. The existing `FFTAnalyzer` class stays; the wrapper composes it.
   - The video path in `app.py` runs a *list* of analyzers (currently one) and publishes their merged output to the bus.

3. **Engine migration with compat shims.**
   - `AudioEngine` holds a `FeatureBus`. Keep `set_fft_data/set_line_data/set_motion_data` as thin shims that publish to the bus (so `app.py` changes stay minimal), and keep `get_data()` returning the legacy-shaped `{'fft','line','motion'}` dict assembled from the bus — the mixer and gates keep working unchanged.
   - Add `get_features()` returning the raw snapshot, for future consumers.

4. **Mixer unchanged in behavior.** `Mixer.update(data)` keeps its current signature and dispatch. (A `update_features(features)` entry point may be added but must delegate to the existing path.)

5. **`scripts/smoke_test.py` — headless regression check (no camera, no audio device).**
   - Synthesize a fringe-like frame/line (sinusoid of known spatial frequency + mild noise, 8-bit range), run: LineProfileAnalyzer → bus → `mixer.process()` for ~20 buffers of 2048 samples.
   - Assert: output is finite, non-silent (RMS above a small threshold), and the published features include the documented names with sane values (e.g. `fringe.num_peaks >= 2`, `0 < fringe.contrast <= 1`).
   - Also run one "no fringes" frame (flat + noise) and assert the analysis reports `< 2` peaks (the gate's silence condition).
   - This script is the acceptance test — make it runnable as `python scripts/smoke_test.py` with a clear pass/fail summary.

6. **Verify.** Run the smoke test. Attempt `python -m sonifringe` — if no camera/audio hardware is available in your environment, note that in the report rather than forcing it.

### Out of scope (Phase 2+ — do NOT start these)

PhaseMapAnalyzer (Zernike), polar 2D-FFT analyzer, optical-flow analyzer, the feature→parameter mapping/routing layer, the feedback-send output. They are listed in TODO.md and will be specced separately.

### Deliverable

Write **`V2_REPORT.md`** at the repo root when finished:
- What changed, file by file, and why.
- The feature-name schema you settled on.
- How it was verified (smoke test output pasted in; whether the app was launched).
- Any deviations from this brief and their justification.
- Open questions / risks for Phase 2.

Then stop. Do not merge to `main`.
