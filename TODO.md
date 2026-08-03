# SoniFringe — Future Work

## Feedback control (agreed, high priority — post-Bengaluru if not sooner)

- [ ] **Dedicated feedback exciter/speaker on the breadboard** — a separate physical transducer whose only job is closing the acoustic loop, independent of the audience PA. Loop gain becomes a performable parameter.
- [ ] **Feedback send in the engine** — route a *separate mix* to the exciter output channel (needs multi-channel interface or asymmetric L/R use), with its own gain fader, MIDI-mappable. Key insight from live testing: low frequencies couple into the structure and pulse satisfyingly; higher octaves kill the fringes. A low-weighted exciter mix (sub + motion pulses) widens the usable sonic range of the room mix dramatically, since the room mix no longer has to be the feedback path.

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

- [ ] Confirm radial fringes: slide the +300 mm expander lens a few mm *closer* to the −50 mm lens (breaks the 250 mm afocal spacing → gentle divergence), set a 5–30 mm arm mismatch on the stage, null the tilt until rings close.
- [ ] Wavelength measurement demo: count rings vs micrometer travel, λ = 2d/N (expect 244 nm per ring at 488 nm).
- [ ] Coherence-length measurement: contrast vs stage position; look for periodic contrast revivals (multi-mode diode signature).
- [ ] Note: zero-tilt breathing field has <2 peaks → fringe gate closes. Decide: gate toggle in UI for that demo, or treat silence as the point.
