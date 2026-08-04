# SoniFringe — Future Work

## Feedback control (agreed, high priority — post-Bengaluru if not sooner)

- [ ] **Dedicated feedback exciter/speaker on the breadboard** — a separate physical transducer whose only job is closing the acoustic loop, independent of the audience PA. Loop gain becomes a performable parameter.
- [ ] **Feedback send in the engine** — route a *separate mix* to the exciter output channel, with its own gain fader, MIDI-mappable. **No new hardware needed:** the engine is currently dual-mono (one synthesis buffer broadcast to both channels — `outdata[:] = output.reshape(-1, 1)`; the mixer's per-channel pans are unused placeholders). Repurpose the existing stereo pair: **L = room mix, R = feedback/exciter mix**, split with a TRS→2× breakout cable. Key insight from live testing: low frequencies couple into the structure and pulse satisfyingly; higher octaves kill the fringes. A low-weighted exciter mix (sub + motion pulses) widens the usable sonic range of the room mix dramatically, since the room mix no longer has to be the feedback path.

## v2 sequencing (agreed after Phase 1 review, 2026-08-04)

Phase 1 (feature bus) is **done and merged to `main`** (2026-08-05, after interactive test — audio + UI confirmed working). Phase 2a session in progress on `v2/analysis-worker`.

- [ ] **Phase 2a — analysis worker thread + frame-pipeline extraction.** Analysis currently runs on the UI thread (16 ms QTimer in app.py) — UI interaction starves the feature stream mid-performance, and 2D analyzers would freeze the UI. Extract the frame pipeline (source → blend → line extraction → analyze → publish) into its own class running on a worker thread; UI consumes bus snapshots for display. Add a frame timestamp/sequence number to the bus so consumers can detect staleness (installation mode: dead camera ⇒ silence, not a frozen drone).
- [ ] **Phase 2b — mapping on the publish side + time-based smoothing.** Move `mixer.update()` out of the audio callback to the analysis worker (callback becomes pure generate-and-mix). Centralize temporal smoothing in seconds, not per-call coefficients — translating existing tuned values (0.15/frame @ 60 fps ≈ 100 ms; 0.4 ≈ 33 ms) to preserve the musical feel. Add a deterministic/seeded test mode enabling golden-render regression (diff actual rendered samples before/after migrations).
- [ ] **Phase 2c — first 2D analyzers** (polar FFT first: cheapest, fixes the orientation limitation; then Zernike). Synth signature unification happens here, one synth at a time, guarded by golden renders.

## SoniFringe v2 — full-2D analysis modes

Guiding principle: sonification must *convey* information — direct, intuitive, explainable. No smoke and mirrors.

- [ ] **Feature-bus refactor** (enabler, small): generalize the engine's fixed `{'fft','line','motion'}` dict into an open features dict; analyzers become pluggable modules on the video thread, each publishing named features; synths declare what they consume. Line-profile mode becomes just the first analyzer.
- [ ] **Polar 2D-FFT analyzer** — radial profile (orientation-independent spacing spectrum → additive engine; fixes the fringe-orientation limitation of the line profile) + angular profile (orientation → pan/timbre, angular spread → width).
- [ ] **Optical-flow analyzer** — dense flow field (Farnebäck, downsampled); divergence distinguishes rings blooming vs collapsing (→ opposing musical gestures), translation → pan in drift direction, curl → swirl. Supersedes/extends the motion synth.
- [ ] **Phase-demodulation / Zernike analyzer** — Fourier-transform fringe analysis: 2D FFT → isolate carrier lobe → inverse FFT → unwrap → live wavefront phase map → least-squares Zernike fit over a detected pupil mask. Each coefficient (tilt, defocus, astigmatism, coma…) is a smooth, physically meaningful control signal → one voice each. Requires tilted (carrier) fringes — i.e. the standard linear alignment.
- [ ] **FM repurposed as the voice of the residual** — drive FM mod depth from the *unexplained* wavefront error (RMS residual after the Zernike fit): the modelled aberrations get clean voices, and what the model cannot explain — turbulence, decoherence — growls. Makes FM information-carrying instead of decorative.
- [ ] Modes should be **mixable**, not exclusive: e.g. waveform (line profile) + additive (polar 2D) + flow (motion) simultaneously.

## Standalone / longitudinal installation

- [ ] **Homeostat mode** — Dynamixel on a kinematic mount's fine adjuster screw (screw reduction gives sub-fringe resolution from 0.088° servo steps; absolute encoder allows re-zeroing). Slow control loop uses the fringe measurement itself (fringe phase / Zernike tilt) as the sensor and holds the system at a chosen set point near the edge of instability — drifting with the day, correcting, overshooting. The correction signal is part of the piece (the LIGO parallel: the servo effort *is* data).
- [ ] **Audience controls (minimal):** feedback-gain dial (exciter send); optionally one bounded tilt knob implemented *through* the servo (software limits, slow auto-re-zero after interaction) — never a raw physical adjuster.

## Optics experiments (Bengaluru residency)

- [x] **Radial fringes CONFIRMED (2026-08-05).** Gentle defocus was far too little — the beam must be strongly diverging. Working arrangement: **−50 mm concave close against the cube beamsplitter** (this does the strong diverging), convex lens upstream between laser and −50 just gathering the beam so less light is wasted. Ring density ∝ divergence × arm mismatch; weaker concave lenses (back in London studio) allow trading divergence for arm mismatch.
- [x] **Contrast revivals CONFIRMED** — periodic high-contrast returns across the full stage travel (multimode comb rephasing). Measure revival spacing → laser cavity optical length = spacing/2.
- [ ] Wavelength measurement demo: count ring **collapses at the centre** during travel (NOT before/after totals — density stays constant, rings recycle from the edge), λ = 2d/N. Slow-mo video counting works; steady-wind audible version: centre blinks at f = 2v/λ.
- [ ] Note: zero-tilt breathing field has <2 peaks → fringe gate closes. Decide: gate toggle in UI for that demo, or treat silence as the point.

## Performance polish (pre-performance, after Phase 2a)

- [x] **Feedback speaker on breadboard CONFIRMED working** as independent controllable feedback level (via 3.5 mm splitter for now — both outputs carry the same mono mix; the *different-mix* send needs a multi-out interface, see Feedback control section).
- [ ] **Pitch glide control.** Current pitch changes use fixed one-pole smoothing (additive: 0.3/0.15 per buffer; FM: 0.3/0.1; waveform: 0.1) — an exponential fast-then-crawl that sounds "software-y." Expose a glide control per synth (or global): time in ms (converted to per-buffer coefficient), plus consider a *constant-rate* glide mode (linear in log-frequency, semitones/sec — sounds like intentional portamento rather than settling autotune). Note: `WaveformSynth.portamento` exists but is currently dangling (setter stored, never applied in generate()) — wire it or remove it.
- [ ] **Ring-counter readout** for the wavelength demo: track central-intensity cycles of the bullseye, display running count N (and λ estimate given entered micrometer travel). Workshop tool; small widget or analysis-terminal line.
- [ ] **Simulator noise cost** — enabling noise in the pattern simulator causes overruns; hugely expensive for some reason (likely per-frame full-resolution random generation on the analysis path). Low priority (simulator rarely used live) but worth a quick profile/fix in the polish pass — it also stress-tests the worker thread nicely.
- [ ] Matthew's performance/UI niggle list (to be collected) — keep minimal, essentials only.
- [ ] **Radial (polar) analysis toggle** — workshop demo only, default off, performance stays on line-profile mode.
