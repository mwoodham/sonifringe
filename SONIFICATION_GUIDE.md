# SoniFringe — How the Sonification Works

*A guide for workshops and performances. Each section has two layers: **"For the audience"** — a plain-language explanation you can say out loud — and **"Under the hood"** — the technical detail of what the code actually does, so you can answer any question that comes up.*

---

## 1. A Simple Introduction to Interferometry

### For the audience

Drop two pebbles into still water. Each makes ripples. Where the ripples meet, something interesting happens: where two crests arrive together they stack into a bigger wave, and where a crest meets a trough they cancel — flat water where you'd expect waves. This is **interference**, and it's something all waves do.

Light is a wave too — so light can interfere with light. Two beams, combined the right way, can add up to brightness or cancel into **darkness**. We don't normally notice this because ordinary light is a jumble of waves out of step with each other. Laser light is special: all its waves march in step — it's *coherent* — which makes the interference visible.

An **interferometer** is a machine built around this trick:

1. **Split** one laser beam into two identical halves.
2. **Send** each half down a different path, bouncing off a mirror at the end.
3. **Recombine** them and look at the result.

If the two paths were exactly the same length, the waves come back in step and reinforce. If one path is even slightly longer — by a fraction of a wavelength of light, less than a thousandth of a millimetre — they come back out of step and start cancelling. Across the width of the beam, this shows up as stripes of light and dark: **interference fringes**.

The fringes are a *map of the difference between the two journeys*. Anything that changes either path — a mirror shifting by nanometres, warm air drifting through a beam, a footstep flexing the table — moves the fringes. That extreme sensitivity is why the same design (the **Michelson interferometer**, invented in the 1880s) scaled up to 4 km arms became LIGO, which detects gravitational waves from colliding black holes: ripples in space itself, a thousandth the width of a proton.

What SoniFringe does: a camera watches the fringes, software reads their shape, spacing, clarity, and motion — and turns those measurements into sound, live. In science, interferometers listen to the universe. Here, we let one speak.

### Key vocabulary (useful in Q&A)

| Term | Meaning |
|---|---|
| Coherence | Waves locked in step with each other — what lasers have and lightbulbs don't |
| Fringe | One stripe of the light/dark interference pattern |
| Fringe spacing | Distance between neighbouring bright stripes — set by the *angle* between the two recombined beams |
| Contrast / visibility | How deep the dark stripes are vs the bright ones — how "clean" the interference is |
| Phase | Where a wave is in its cycle; interference is all about the phase *difference* between the two paths |
| Path difference | The extra distance one beam travels; one full wavelength of extra path = fringes shift by one full stripe |

### 1.1 What Each Control on This Instrument Actually Does

There are only three meaningful "knobs" on the optics, and each one owns a different property of the pattern:

| Control | What it changes physically | What you see |
|---|---|---|
| **Kinematic mirror tilt** | The *angle* between the two recombined wavefronts (a wedge) | Fringe **spacing and orientation**. More tilt = tighter stripes; the stripes run perpendicular to the tilt direction. Zero tilt = stripes wider than the beam (one broad fringe) |
| **Translation stage (micrometer)** | The *path-length difference* between the arms | Fringe **phase** (stripes march sideways / rings breathe in or out) — and, on a larger scale, fringe **contrast** (see coherence, below) |
| **Beam expander lens spacing** | The *curvature* (divergence) of the wavefronts entering the interferometer | Fringe **geometry**: collimated → straight fringes only; diverging + unequal arms → concentric **rings**. Ring density ∝ divergence × arm mismatch — and in practice the divergence must be *strong* (confirmed on this setup: rings appeared with the −50 mm concave lens close to the beamsplitter doing the diverging, and the convex lens upstream only gathering the beam so less light is wasted; a few mm of defocus of the collimated pair gives one ring wider than the whole beam) |
| Final magnifying lens | Image size on the screen | Nothing about the physics — pure projection |

**Why alignment feels so touchy:** tilting a mirror by θ deflects its beam by 2θ, and the fringe spacing is roughly λ divided by that angle. For fringes 1 mm apart at 488 nm, the two beams must agree in direction to within ~0.03° — about a hundredth of a degree. The entire universe of visible fringes lives inside a tiny fraction of one turn of the adjuster screw; everything outside that window looks like "two spots that won't cooperate."

**What the translation stage really does — two effects at two scales:**

- **At the nanometre scale: phase.** Every **244 nm** of mirror travel (λ/2 for the 488 nm laser — the light goes out *and* back, so mirror motion counts double) shifts the pattern by exactly one fringe: one stripe-width of sideways march, or — in a ring pattern — exactly one ring born at, or swallowed by, the centre. This is perfectly quantised: rings don't come in fractions.
- **At the millimetre scale: coherence.** A real laser's waves only stay in step with themselves over a finite distance — the **coherence length**. When the arms are equal, the recombining waves are "the same age" and interfere with full contrast. As you wind the stage away from balance, you're asking younger light to interfere with older light; beyond the coherence length they no longer agree, and the fringes wash out. **So the stage feels like a contrast knob when you turn it by hand** — the 244-nm-per-fringe phase motion is far too fine to follow at hand speed (one micrometer division of 5 µm is ~20 fringes flashing past), and what survives to the eye is the slow contrast envelope. Both readings of the knob are true; they just live three orders of magnitude apart.

**Why one fringe per λ/2 — properly intuiting the factor of two.**

A fringe pattern is a map of the *path difference* between the two arms, drawn in light. Wherever the two journeys differ by a whole number of wavelengths, the waves arrive back in step — bright. Where they differ by an extra half-wavelength, they arrive opposed — dark. So the entire pattern repeats every time the path difference changes by exactly **one wavelength**: add 488 nm of extra journey and the pattern looks identical again, having scrolled by exactly one fringe.

Now the factor of two. The mirror sits at the far end of a *round trip*: light goes beamsplitter → mirror → beamsplitter. Move the mirror 1 nm closer and you shorten the outbound leg by 1 nm *and* the return leg by 1 nm — the journey shrinks by 2 nm. The everyday version: stand facing a mirror and step 10 cm toward it — the gap between you and your reflection closes by 20 cm, because your image approaches you at double speed. The light experiences exactly that doubling.

Put together: one fringe of scroll requires one wavelength (488 nm) of path change; mirror motion counts double; so the mirror only needs to move **488 / 2 = 244 nm**. That's the entire derivation — *the pattern repeats every wavelength of path, and the mirror moves half because of the round trip.*

(What "one fringe of scroll" looks like: linear fringes slide sideways by exactly one stripe-spacing, back to an identical-looking pattern; in a ring pattern, exactly one ring is born at — or swallowed by — the centre.)

### 1.2 Facts You Can Perform (measuring the invisible by eye)

- **Measure the wavelength of light with a micrometer.** Set up rings, turn the stage slowly in one direction, and count rings collapsing into the centre: **λ = 2d / N** (d = stage travel, N = rings counted). Count 50 rings and you'll have travelled ~12.2 µm; read that off the micrometer and you've measured 488 nm to a few percent — by eye, with a hand tool. This is not a demonstration *of* the real method; it **is** the real method: Michelson used exactly this counting to express the standard metre in wavelengths of light (1893), won the 1907 Nobel Prize (America's first in the sciences), and in 1960 the metre itself was *redefined* — from a platinum-iridium bar in a Paris vault to 1,650,763.73 wavelengths of krypton-86 light, counted by interferometry. For decades, the ruler of the world was an interference pattern. (Since 1983 the metre is defined by the speed of light — light's distance in 1/299,792,458 of a second — but when a national lab realizes a metre in practice, it still counts laser fringes. The definition moved on; the counting never stopped.)
  - *Practical notes:* one ring is only 0.244 µm of travel; on this stage's micrometer one division = 5 µm ≈ **20.5 rings**, so count across several divisions to beat the reading error. Turn very slowly, in one direction only (backlash), count in groups of ten — or film the bullseye and count from the video.
  - *The workshop protocol (two-person):* one person winds **exactly 5 divisions = 25 µm** while another films the bullseye's centre; the group counts collapse events from the playback. Then **λ (nm) = 50,000 / N** — expect N ≈ 102, giving ~490 nm. Winding at about one division per 15–20 s puts the collapses at 1–1.5 per second: countable even at normal playback speed, with slow-mo as the safety net. Run it twice (approaching the start point from the same direction both times) and average.
  - *What NOT to count:* the total number of rings visible barely changes as you wind — ring **density** is set by the beam curvature, so as one ring collapses into the centre a new one slides in from the edge, and before/after totals come out nearly equal. The wavelength lives in the number of **collapse (or birth) events at the centre during the motion** — watch the bullseye's eye, not the whole pattern.
  - *The sonic version:* wind at a steady speed v and the centre blinks at frequency f = 2v/λ — at 5 µm/s, a ~20 Hz throb. Measure the blink rate and you've measured the wavelength of light **by ear**: λ = 2v/f.
- **Press the table: Hooke's law and a thermometer, live.** Pressing the breadboard scrolls the fringes because the aluminium genuinely bows — elastically, by nanometres to microns — and the interferometer resolves it. Deflection is proportional to force, so fringes-scrolled is a working force gauge: press twice as hard, scroll roughly twice the fringes, release and they scroll straight back. But merely *touching* the metal leaves a different signature: a slow drift that lingers after you let go — finger heat. Aluminium expands ~23 µm per metre per °C, so a hundredth of a degree of warming moves the pattern by whole fringes. Press = spring (instant, reversible); touch = thermometer (slow, lingering). The instrument tells the two apart by their timing.
- **Measure the inside of the laser (contrast revivals).** Wind the stage away from equal arms and the contrast fades — then, further on, it *comes back*, and again, periodically, across the whole travel (confirmed on this setup). Here's what's happening. A laser is itself built around an interferometer: two mirrors facing each other (the Fabry–Pérot cavity) with the gain medium between them, and only waves fitting an exact whole number of half-wavelengths between those mirrors survive. This laser runs several of those allowed wavelengths at once — an evenly spaced **comb** of wavelengths. To be clear: these are *not* different colours in any visible sense — all of them are "488 nm" to the eye and to most instruments, differing from each other by roughly a millionth of a percent (like a choir singing the same note with each voice a few cents apart: one note to the ear, but they beat against each other). The interferometer is the only instrument in the room sensitive enough to tell them apart. Each of these wavelengths draws its own fringe pattern with a slightly different period in path difference: at zero path difference all the patterns coincide (deep contrast); wind away and they slip out of register (one colour's bright bands fill another's dark — washout); but because the comb is evenly spaced there is a path difference where every mode has slipped a *whole number* of cycles against its neighbours and all the patterns line up again — revival. Two metronomes at slightly different tempos, drifting apart and snapping back into step. Crucially, the laser itself never changes as you wind — it is not "less coherent" anywhere; each mode alone would fringe over metres. The micrometer is scanning the *agreement between the modes*, and that agreement is periodic. **The measurement: distance between revival peaks ÷ 2 = the optical length of the laser's internal cavity.** The inside of a sealed device, read from the outside with a thumbscrew. (The standard advice "make the arms equal for best contrast" is the universally safe rule — zero path difference works for every laser; the revivals are the multimode bonus.)
- **Hear a footstep in nanometres.** Once sound is on: any audible fringe event means mirror motion of order 100 nanometres. A firm footstep that visibly jumps the pattern by a few fringes moved the mirror about a thousandth of a hair's width.

### 1.3 From This Table to LIGO

Most audiences have heard of LIGO. The honest, wonderful claim to make: **this instrument and LIGO are the same drawing.** One laser, one beamsplitter, two arms, two mirrors, recombination, a detector watching the interference. Everything else is scale and refinement:

- **Scale:** LIGO's arms are 4 km long, and each one is a resonant cavity that bounces the light back and forth ~300 times — an effective path over 1,000 km. The mirrors are 40 kg cylinders of fused silica polished to atomic smoothness.
- **Operating point:** LIGO parks itself on the **dark fringe** — the output is held in perfect destructive interference, total darkness, and a photodetector stares at that darkness. A passing gravitational wave stretches one arm while squeezing the other; for that instant the cancellation fails and a flicker of light leaks out. *LIGO is a machine for listening to darkness.* (On this table, that's the zero-tilt state where the whole field breathes bright and dark as one.)
- **Sensitivity:** it resolves arm-length changes of about 10⁻¹⁹ m — one ten-thousandth the width of a proton. The first detected gravitational wave (GW150914, two black holes colliding 1.3 billion light-years away) moved the mirrors by a few thousandths of a proton-width. Same fringe physics as the 244 nm rings on this table; "just" 12 orders of magnitude more delicate.
- **Isolation — and its limits:** LIGO's mirrors hang from quadruple pendulums on actively-stabilised platforms — the billion-dollar version of this table's concrete, foam, and rubber stack. And even that isn't enough on its own: LIGO can't just *block* the world, it must actively push back, with servo loops continuously nudging the mirrors to hold the dark fringe. **The correction signal — how hard the servos had to push — is itself part of the measurement.** An interferometer this sensitive can never be merely protected from the world; it must be in constant negotiation with it. This performance's feedback loop is the same negotiation, made audible.
- **The deepest connection — LIGO's data is sound-shaped.** Gravitational-wave signals arrive in the band from tens of hertz to a few kilohertz: almost exactly the range of human hearing. A black-hole merger is a "chirp" — a glissando sweeping up in pitch and loudness as the holes spiral together — and gravitational-wave scientists routinely *listen* to their data to understand it. Sonifying an interferometer is not an artistic liberty bolted onto the science; listening is native to this instrument. In science it listens; here, we let it speak.

### 1.4 Interferometry as Quantum Technology

Everything on this table is classical wave interference — the pebbles-in-water physics, done with light. The quantum turn is this: quantum mechanics says **everything is a wave**. Not just light — atoms, electrons, whole molecules have a wavelength (de Broglie, 1924). And if an atom is a wave, you can build an interferometer out of it: split a single atom's wave into two paths using pulses of laser light, let the two halves travel apart, bring them back together, and read the fringes. The atom interferes *with itself* — it genuinely takes both paths at once until it's recombined. (This is the physics behind the sculpture *Superdecision*: a field of possibilities collapsing into a single outcome.)

Why do this? Because atoms — unlike light — are slow and heavy: they **fall** while they're in flight. Gravity writes its fingerprint into the phase difference between the two paths, and the fringes read it out with staggering precision. Atom-interferometer **gravimeters** measure the local pull of gravity to parts per billion — sensitive enough to detect a tunnel or void beneath a street from above it, watch a water table drop, track magma moving under a volcano, or let a submarine navigate without GPS by feeling the gravity map slide past. These instruments are leaving the lab and becoming survey tools right now: quantum technology in the most literal sense — devices whose working principle *is* a quantum superposition.

At the frontier this scales up: **AION** — the Atom Interferometer Observatory and Network, the project this work grew from — links atom interferometers to hunt for ultralight dark matter and for gravitational waves in a frequency band LIGO can't reach. Matter waves listening where light waves fall quiet.

The through-line to hand an audience: **it's the same drawing every time.** Split one wave, send it down two paths, recombine, read the stripes. Do it with light across this table and you hear a footstep in nanometres. Do it with light across four kilometres and you hear black holes collide. Do it with an atom's own wave and you weigh the Earth beneath a square metre of pavement.

---

## 2. The Signal Chain — From Photons to Sound

```
  LASER → beamsplitter → two mirrors → recombined beam → screen
                                                            │
                                              CAMERA (30–60 fps, threaded)
                                                            │
                                  A line is sampled across the fringe pattern
                                  ("the line profile" — brightness vs position)
                                                            │
                    ┌───────────────────────────────────────┤
                    │                                       │
            FFT ANALYSIS (512-bin)                  DIRECT MEASUREMENTS
        spatial frequency spectrum            fringe spacing · contrast ·
                    │                         peak count · motion · visibility
                    │                                       │
                    └───────────────┬───────────────────────┘
                                    │
                     ┌──────────────┼──────────────┬──────────────┐
                     │              │              │              │
                 ADDITIVE       WAVEFORM          FM           MOTION
              "the spectrum"  "the shape"   "the chaos"    "the change"
                     │              │              │              │
                     └──────────────┴──────┬───────┴──────────────┘
                                     4-CHANNEL MIXER
                              (levels, mutes, solos, motion
                               amplitude-modulation routing)
                                           │
                                    FRINGE GATES
                          (no real fringes → no sound;
                           fringe clarity → loudness)
                                           │
                                   EFFECTS CHAIN
                            (chorus → delay → reverb)
                                           │
                              MASTER VOLUME + SOFT LIMITER
                                           │
                                       SPEAKERS
                                           │
                              …which vibrate the table,
                              which moves the fringes,
                              which changes the sound → ∞
```

**The one-sentence version for the audience:** *the camera reads the stripes; four different "listeners" each pay attention to a different quality of the pattern — its spectrum, its shape, its messiness, and its movement — and each turns what it hears into a different voice of the sound.*

**The core input** to everything is the **line profile**: a single row of pixels sampled across the fringe pattern, giving a curve of brightness versus position. Clean fringes make this curve a beautiful oscillation; a smeared blob makes it a lumpy wobble. Everything downstream is a different way of listening to that curve as it changes ~30 times a second.

---

## 3. The Analysis Layer — What the Software Measures

*(`sonifringe/analysis/fft.py`)*

### For the audience

Before any sound is made, the software measures the pattern the way a scientist would: How far apart are the stripes? How many are there? How crisp are they — deep black between bright bands, or washed-out grey? And is the pattern holding still or shifting? Those four numbers — spacing, count, contrast, motion — are the "senses" all four synthesizers share.

### Under the hood

Each video frame, the line profile is:

1. **Resampled to 512 samples** and normalized (zero mean, unit variance).
2. **Windowed** with a Hann window (reduces spectral leakage at the edges).
3. **FFT'd** (real FFT → 257 magnitude bins covering spatial frequencies from "one broad hump across the whole line" up to "a stripe every 2 pixels"). The DC bin is zeroed; magnitudes are normalized to the loudest bin.

Alongside the spectrum, four direct measurements:

- **Fringe spacing** — `scipy.signal.find_peaks` on a lightly smoothed line (5-px box blur), requiring a *prominence* of ~10 intensity units (rejects laser speckle) and ≥5 px between peaks. The mean gap between consecutive peaks, exponentially smoothed (responsiveness 0.4), is the spacing in pixels. If fewer than 2 peaks are found, it falls back to the FFT's dominant bin.
- **Contrast (Michelson visibility)** — `(I₉₅ − I₅) / (I₉₅ + I₅)` using the 5th/95th percentiles instead of raw min/max (noise-robust), with a brightness floor so a dark, noisy sensor doesn't fake high contrast. Measured on the *pre-enhancement* line where available, so it reflects true optical visibility, not the display stretch. Smoothed with coefficient 0.15.
- **Peak count** — the number of detected fringe peaks; used by the FM synth and the audio gate.
- **Fringe visibility (spectral)** — the fraction of spectral power *above* the first 3 bins. The lowest bins hold the broad brightness envelope of the blob; genuine fringe modulation lives higher up. Crisp fringes → high; smeared → low.

---

## 4. The Four Voices

The mixer defaults tell you the intended balance: **Additive 0.7, FM 0.3, Motion 0.2, Waveform 0.0** (waveform is the wildest — faded in deliberately).

---

### 4.1 Additive Synth — *"The pattern as a chord"*

*(`sonifringe/audio/additive.py`)* — **the physics-direct voice**

#### For the audience

> "This voice plays the pattern's stripes as a chord. The software asks: what stripe-widths are present in this image? Wide stripes become low notes, narrow stripes become high notes, and how strongly each stripe-width appears sets how loud its note is. It's the most honest translation in the whole system: the *spectrum of the image* becomes the *spectrum of the sound*. When I tilt this mirror and the fringes squeeze closer together — listen — the chord climbs."

**Demo:** solo the additive channel. Slowly tilt one mirror so fringes go from wide to narrow — the energy audibly sweeps from low to high. Then defocus/wash out the fringes: the sound goes dull and muffled (contrast → brightness mapping).

#### Under the hood

- A bank of **64 sine oscillators** (waveform selectable: sine/triangle/saw/square), log-spaced across **50–5000 Hz** by default.
- The 257-bin spatial spectrum is resampled to 64 values; each becomes the **target amplitude** of one oscillator. So spatial frequency bin *k* → audio oscillator *k*: literally an image-spectrum → audio-spectrum transplant.
- Amplitudes glide toward their targets (smoothing prevents clicks; slow smoothing = pad-like, fast = percussive). Oscillators below amplitude 0.01 are skipped for efficiency.
- **Contrast → brightness** (on by default): fringe visibility 0–1 maps to a spectral low-pass position (0.2–1.0), so washed-out fringes literally sound muffled. "Brightness" here is an amplitude roll-off curve over oscillator index, not a filter.
- Optional mappings: **spacing → brightness** (narrow = bright timbre, pitch stable), or **spacing → pitch** (10–150 px maps logarithmically and inversely to 440–55 Hz; forces harmonic mode so the 64 oscillators lock to a harmonic series of that fundamental — clean musical pitch tracking).
- Extras: spectral tilt (±6 dB low/high pivot), spread (up to 3% random per-oscillator detune — chorus thickness), sub-oscillator (sine, 1–2 octaves below the fundamental, for body).
- Output is normalized by (active oscillator count)^0.3 — gentle enough to keep loudness, strong enough to avoid clipping.

---

### 4.2 Waveform Synth — *"What you see is what you hear"*

*(`sonifringe/audio/waveform.py`)* — **the literal voice**

#### For the audience

> "This one is beautifully stupid: it takes the brightness curve across the pattern — up at every bright stripe, down at every dark one — and uses that curve *as the shape of the sound wave itself*, tracing it a few hundred times per second like a needle riding a record groove. You are hearing the actual silhouette of the interference pattern. When the fringes are smooth waves, it sounds smooth; when the pattern gets jagged, the sound gets buzzy and raw. Watch the line and the sound change together — they are the same thing."

**Demo:** solo waveform, put the line-profile display prominently on screen. Adjust the mirror gently: the audience can *see* the waveform they're hearing morph in real time. This is the easiest algorithm for an audience to fully "get."

#### Under the hood

- The line profile is normalized to ±1 and resampled into a **512-sample wavetable**. Each new frame *morphs* the table toward the new shape (default rate 0.1 — a smooth crossfade rather than a jump-cut, so the timbre evolves like slow-motion video).
- The table is scanned at a base frequency of **220 Hz** (± octave/detune controls) with linear interpolation.
- **Anti-aliasing:** before playback the table is band-limited by FFT — harmonics that would land above ~0.45 × sample-rate are zeroed. This kills the harsh inharmonic buzz that speckle noise would otherwise alias into, and makes the loop perfectly periodic (no seam click per cycle).
- Extras: circular pre-smoothing of the table; a **unison mode** (up to 7 voices detuned ±50 cents, phase-staggered, crossfaded in by the spread control); **wave folding** (sine-fold with up to 5× drive — turns even a gentle pattern into snarling harmonics); sub-oscillator; one-pole low-pass "brightness" filter (200 Hz–10.2 kHz cutoff).

---

### 4.3 FM Synth — *"The sound of order and disorder"*

*(`sonifringe/audio/fm.py`)* — **the interpretive voice**

#### For the audience

> "This voice doesn't listen to the stripes themselves — it listens to how *orderly* the pattern is. It measures messiness: is the energy concentrated in one clean set of fringes, or scattered everywhere? Clean, coherent fringes make it sing an almost pure tone. Turbulence, misalignment, my hand-warmth stirring the air in the beam — chaos — makes the tone twist and growl. So this is the voice of *coherence itself*: you're hearing how close the two paths of light are to perfect agreement."

**Demo:** solo the FM channel with a clean, high-contrast alignment — near-pure tone. Then hold your hand under one beam path (thermal air currents) or breathe gently across it: the tone audibly roughens and snarls as the chaos measure jumps. Remove your hand; it settles back. This is the most dramatic cause-and-effect demo.

#### Under the hood

Classic FM: a carrier oscillator (default 220 Hz) is phase-modulated by a modulator at `carrier × ratio` (default ratio 2), which is itself modulated by a second operator (ratio 3, chain: op2 → op1 → carrier), plus optional modulator self-feedback. The musical brightness/complexity of FM is set by the **modulation index** — and that is what the pattern drives:

- **Chaos metric** from the spatial spectrum: `spectral flatness × 1.5 + spectral spread × 4.0 + peak-dominance ratio × 0.5`, clipped to 0–1. Flatness (geometric/arithmetic mean ratio) says "noise-like vs tonal"; spread is the spectral standard deviation around the centroid; peak ratio measures how much the top bin dominates its neighbours. Blended 60/40 with a line-domain measure (std of the first difference / std of the line — high-frequency jaggedness).
- **Contrast → modulation** (on by default): *low* contrast adds modulation (up to 50% weight) — decoherence literally sounds complex.
- **Peak count → depth & second operator** (on by default): 2–16 detected fringes map to 0–1, driving both mod depth (70% weight) and the op2 amount — more fringes crossing the line = more sidebands = richer.
- The modulation index is **ramped per-sample across each buffer** (not stepped per-buffer) — otherwise fast fringe motion causes audible clicks at buffer boundaries.
- Optional: spacing → mod ratio *snapped to whole numbers* (1–8). Integer ratios keep FM harmonic, so the timbre steps cleanly through "vowel-like" changes without pitch warble.

---

### 4.4 Motion Synth — *"A Geiger counter for vibration"*

*(`sonifringe/audio/motion.py`)* — **the percussive voice**

#### For the audience

> "The last voice ignores what the pattern looks like and only hears *change*. It compares each camera frame to the one before. When the fringes jump — a footstep, a knock on the table, me touching a mirror — it fires: a pitched blip and a burst of noise, like a Geiger counter clicking when a particle passes. It also makes the other voices tremble in proportion to the movement. So when you hear the whole sound shudder — that was a real, physical vibration passing through this table."

**Demo:** solo motion, then (theatrically) tap the table edge, walk near it, or drop something small — each event fires a distinct pulse. Then un-solo and show the tremolo: wiggle a mirror mount and the whole mix pulses.

#### Under the hood

- **Motion detection:** mean absolute frame-to-frame difference of the line profile (normalized) blended 50/50 with a **cross-correlation shift** estimate (how far the pattern slid sideways — catches fringe drift even when the shape barely changes).
- Motion above a threshold (default 0.02) **triggers a pulse**: a pitched oscillator blip (default 880 Hz, selectable waveform) with an exponential decay envelope, plus a noise burst (white / pink [Voss-McCartney] / brown [integrated white]) scaled by motion intensity.
- Motion also drives **tremolo depth** (motion × 3, clipped to 1) on a ~2 Hz LFO.
- **Cross-modulation:** the mixer routes the tremolo output to amplitude-modulate the additive and FM channels (default amount 0.3), ramped per-sample to avoid clicks — the physical shudder is heard in every voice.

---

## 5. The Honesty Gate — "No fringes, no sound"

*(`sonifringe/audio/engine.py`)*

### For the audience

> "One rule keeps the whole thing honest: if there's no real interference, there's no sound. The software demands actual fringes — at least two genuine stripes with real contrast — before it will open the gate. And the *clearer* the fringes, the louder it's allowed to sing. So the volume you hear is itself a measurement: it's the instrument reporting how coherent the light is right now. If I block one arm — [block it] — the interference is gone, and it falls silent. Both paths, or nothing. That silence is the proof that everything you're hearing comes from the meeting of the two beams."

**Demo:** the arm-block is the money shot — camera still sees plenty of light with one beam, but *no interference*, so: silence. Unblock → the fringes and the voice return together.

### Under the hood

Two conditions must both hold for the gate to open:

1. **Signal gate:** contrast ≥ 0.03 (rejects dark/blank frames — sensor noise can't fake a signal).
2. **Fringe-presence gate:** ≥ 2 detected fringe peaks (a single bright blob is not an interference pattern).

When open, **confidence-to-level** (on by default) scales loudness proportionally with contrast (full volume at contrast ≥ 0.6, adjustable): faint fringes whisper, crisp fringes sing. The gate gain moves through an attack/release envelope (~0.85 s open, ~0.14 s close by default, both adjustable in ms) and is applied as a per-sample ramp — no clicks as it breathes.

Downstream of the gate: a global effects chain (**chorus → delay → reverb**, all classic designs — modulated delay line; feedback delay with damped repeats; Schroeder reverb with 4 parallel combs + 2 series allpasses), then master volume and a **soft limiter** (tanh knee above 0.95) so feedback swells can never harshly clip.

---

## 6. The Feedback Loop — The System Hearing Itself

### For the audience

> "And here's the paradox at the heart of it. These fringes are disturbed by the faintest sound — and I'm using them to *make* sound. The speakers shake the air and the table; the table moves the mirrors by nanometres; the fringes shift; the sound changes; the new sound shakes the table differently… The instrument is listening to its own voice. It can never fully settle — it lives in a loop, in dialogue with itself and with this room. And with you: your footsteps are part of the score."

### Under the hood

The acoustic path closes the loop *physically*: speaker → air/structure vibration → mirror micro-displacement (order of nanometres is enough — one fringe of shift per λ/2 = 244 nm of mirror motion for the 488 nm laser) → fringe motion → motion synth triggers + chaos changes + spacing/contrast modulation → new audio. Loop gain is set by speaker volume, speaker-to-table coupling, and the isolation stack; above a threshold gain the system self-oscillates (pulsing), below it the feedback just colors the behaviour. The vibration isolation (mass + damping layers) is effectively the *feedback attenuator* — which is why isolating "too well" can kill the loop entirely.

---

## 7. Quick Reference — Which Measurement Drives What

| Pattern property | Measured how | Additive | Waveform | FM | Motion | Engine |
|---|---|---|---|---|---|---|
| Stripe widths present (spectrum) | 512-bin FFT of line | oscillator amplitudes | — | — | — | — |
| Line shape | raw line profile | — | **is** the wavetable | jaggedness → chaos | frame diff | — |
| Fringe spacing | peak detection | pitch or brightness (optional) | — | harmonic ratio (optional) | — | — |
| Fringe count | peak detection | — | — | mod depth + op2 | — | gate (≥2 to open) |
| Contrast / visibility | Michelson (P95/P5) | brightness (default) | — | mod depth (inverted) | — | loudness |
| Messiness / disorder | flatness + spread + peak ratio | — | — | mod index (chaos) | — | — |
| Frame-to-frame change | diff + cross-correlation | tremolo (via routing) | — | tremolo (via routing) | pulses + noise + tremolo | — |

---

## 8. Suggested Demo Order (workshop)

1. **See it first**: fringes on screen, all channels muted. Tilt a mirror — stripes widen/narrow. Block one arm — pattern vanishes. *(Interference needs both paths.)*
1b. **Measure the wavelength** (if rings are set up): count rings while winding the micrometer — λ = 2d/N. Let a participant do the counting.
2. **Waveform** solo — the literal voice; see and hear the same curve.
3. **Additive** solo — the spectrum-chord; sweep fringe spacing.
4. **FM** solo — order vs chaos; hand-warmth in the beam path.
5. **Motion** solo — the Geiger counter; a tap on the table.
6. **The gate** — block an arm mid-sound: silence as proof of honesty.
7. **Full mix + feedback** — bring up the speakers' coupling and let the system find its own pulse.

### Extended demo menu (for a 2-hour workshop)

Every one of these is a real measurement or a real physical effect — nothing staged:

1. **Both paths or nothing** — block one arm: plenty of light, zero interference, silence.
2. **Collimated vs diverging** — drop the diverging lens in and out: straight fringes ↔ bullseye. The intuition is visual: flat wavefronts can only differ by angle (stripes); curved wavefronts differ by curvature (rings).
3. **Measure the wavelength of light** — count ring-collapses at the bullseye's centre against micrometer travel: λ = 2d/N. Hand a participant the counting (or the slow-mo phone video).
4. **Measure the wavelength by ear** — wind at a steady speed; the centre throbs at f = 2v/λ.
5. **Measure the inside of the laser** — wind until contrast dies and revives; revival spacing ÷ 2 = the laser's internal cavity length.
6. **The nanometre force gauge (Hooke's law)** — press the breadboard: fringes scroll in proportion to force, and scroll back on release.
7. **The finger thermometer** — *touch* (don't press) the metal: a slow, lingering drift from a hundredth of a degree of warming. Press = spring, touch = thermometer — distinguished by their timing.
8. **See the air** — hold a hand (or an unlit lighter's gas stream, or a slow exhale) under one beam path: warm air and gas have a different refractive index, and the fringes swirl like heat haze. You are watching air.
9. **The human seismometer** — participants jump or step at increasing distances: how far away can the instrument feel you? Calibrates the "tread lightly" request for the performance.
10. **Find the table's resonance** — with the feedback speaker on the breadboard, sweep a tone and watch for the frequency where the fringes dance hardest: measuring the structure's resonant mode using light.
11. **The breathing field** — null the tilt with a collimated beam: the whole pattern brightens and darkens as one. This is LIGO's operating condition (and note: with no fringes to count, the honesty gate falls silent — the software refusing to fake it).
12. **Close the loop** — raise the feedback gain until the system begins to pulse on its own; back it off and let it settle. The instrument in dialogue with itself.
