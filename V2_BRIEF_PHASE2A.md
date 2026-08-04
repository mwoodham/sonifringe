# SoniFringe v2 — Coding Session Brief, Phase 2a

## Analysis worker thread + frame-pipeline extraction

You are working on SoniFringe (see CLAUDE.md). Phase 1 (feature bus) is complete — read `V2_BRIEF.md` and `V2_REPORT.md` first for what already exists (FeatureBus, LineProfileAnalyzer, compat shims, `scripts/smoke_test.py`).

### Goal

Analysis currently runs on the Qt **UI thread** via a 16 ms QTimer in `app.py`: pattern update, blending, line extraction, `LineProfileAnalyzer`, and the bus publish all execute between repaints. Consequences: (a) UI interaction — slider drags, dialogs, slow repaints — starves the feature stream, so the sonification runs on stale data precisely during live-performance interaction; (b) future 2D analyzers (polar FFT, Zernike, optical flow) would freeze the UI. Move the analysis path to a dedicated worker thread; the UI becomes a consumer of snapshots.

### Ground rules (same as Phase 1, non-negotiable)

1. Branch `v2/analysis-worker` — from `main` if `v2/feature-bus` has been merged, otherwise from `v2/feature-bus`. State which in the report. Never commit to `main` directly; there is a live performance within days.
2. **Behavior-preserving:** same sound, same UI capability, same MIDI/preset behavior. Any unavoidable behavior delta must be listed in the report.
3. **Audio callback and synth DSP untouched.**
4. **Qt discipline:** widgets are only ever touched from the UI thread. The worker communicates exclusively through the FeatureBus (and a small thread-safe holder for the latest display frame). Prefer the UI polling snapshots on its existing timer over cross-thread signals carrying numpy arrays.

### Tasks

1. **Extract `FramePipeline`** (new module, e.g. `sonifringe/pipeline.py`): the per-frame path currently inlined in `app.py` — source selection → corrections/blend → line extraction → run analyzer list → merge → publish to the bus. It owns the analyzer list and knows nothing about Qt. `app.py` keeps ownership of *configuring* the pipeline (which line, which analyzers, parameters from UI controls) via thread-safe setters (plain attribute writes of scalars are acceptable — follow the existing cross-thread convention and document it in the module docstring).
2. **Worker thread** (`threading.Thread`, daemon, clean shutdown on app close): loop that takes the **newest** camera frame (drop, never queue, stale frames — latest-wins, same semantics the QTimer effectively had), runs `FramePipeline.process(frame)`, publishes features. Target the camera rate; measure actual rate.
3. **UI consumption:** the existing QTimer stops doing analysis and instead reads (a) the bus snapshot for widgets that display measurements (FFT display, line profile, analysis terminal, etc.), and (b) a thread-safe "latest processed frame + line" holder for the pattern display. The UI must render the *same values* the audio hears — one analysis, two consumers.
4. **Staleness metadata:** publish `meta.seq` (monotonic counter) and `meta.time` (`time.monotonic()`) with every feature publish. Add an *optional, default-OFF* engine behavior: close the gate if features are older than a threshold (e.g. 0.5 s) — setter provided (`set_stale_gate_enabled` / threshold), no UI required yet. Default off because it is a behavior change; it becomes installation-mode insurance later (dead camera ⇒ silence, not a frozen drone).
5. **Perf visibility:** publish `meta.pipeline_fps` and `meta.pipeline_ms` as features so the existing analysis/status UI can show them (wire into the analysis terminal only if trivial; otherwise just publish).
6. **Extend `scripts/smoke_test.py`:** add a worker-mode test — feed synthetic frames through the real `FramePipeline` + worker thread for ~2 seconds, assert features flow with increasing `meta.seq`, sane `meta.pipeline_fps`, and that `mixer.process` on the snapshots produces finite, non-silent audio. Keep all Phase 1 checks passing.

### Verification

- Smoke test passes (old + new checks) — paste the output in the report.
- Launch `python -m sonifringe`: confirm the app runs, displays update, and analysis continues at full rate while interacting with the UI (drag a slider continuously and watch `meta.pipeline_fps` hold steady — this is the point of the whole phase; report the observed numbers).
- If no camera/audio hardware is available, use the app's synthetic pattern source if present, and note limitations honestly.

### Out of scope

Polar 2D-FFT / Zernike / optical-flow analyzers, the mapping layer (Phase 2b), moving `mixer.update()` off the callback (Phase 2b), any effects-chain optimization, the feedback send.

### Deliverable

`V2_REPORT_PHASE2A.md` at the repo root: what changed file-by-file, threading model diagram (which thread touches what), verification output, deviations, risks for Phase 2b. Then stop. Do not merge.
