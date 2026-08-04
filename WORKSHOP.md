# Between Paths — Workshop Companion

*Everything needed to run the workshop: the talk narrative, plain-language explanations, demo protocols, and a numbers cheat-sheet. Deep technical detail lives in SONIFICATION_GUIDE.md.*

---

## 1. Suggested Shape (2 hours)

1. **Talk** (20–30 min) — the narrative arc below.
2. **Mini-performance** (5–10 min) — sound on, lights low, let the instrument speak before explaining it.
3. **Apparatus walk-through** (15 min) — follow the beam: laser → lenses → beamsplitter → mirrors → recombination → screen → camera → software. The block-an-arm demo lands here.
4. **Hands-on stations** (30–40 min) — small groups rotating (only ~3 people fit at the instrument): mirror tilt + micrometer / press & touch demos / see-the-air. Others explore the sonification controls or the projected display.
5. **The measurements** (20 min, back together) — wavelength by ring counting; inside-the-laser via revivals.
6. **Finale** (10 min) — close the feedback loop, let the system pulse, fade it out. Questions.

---

## 2. The Talk — Narrative Arc

**Pebbles.** Drop two pebbles into still water. Where ripples meet: crests stack into bigger peaks, or crest meets trough and the water goes flat where you'd expect waves. This is *interference* — something all waves do.

**Light is a wave.** So light can interfere with light: two beams, combined the right way, can add to brightness — or cancel into *darkness*. We never notice because ordinary light is a jumble of out-of-step waves. Laser light is *coherent* — all its waves march in step — which makes interference visible.

**The interferometer.** Split one beam into two identical halves; send each down a different path to a mirror; bring them back together. Identical paths → waves return in step. One path longer by even a fraction of a wavelength → they return out of step and cancel. The result: stripes of light and dark — *fringes* — a map of the difference between the two journeys.

**The sensitivity.** The fringes move if either path changes by nanometres: a mirror flexing, warm air drifting through a beam, a footstep. This same design — the Michelson interferometer, 1880s — scaled to 4 km arms is LIGO, which heard black holes collide via ripples in space a thousandth of a proton wide.

**The quantum turn.** Quantum mechanics says *everything* is a wave — atoms too. Build an interferometer from a single atom's wave (it genuinely takes both paths at once — the physics behind *Superdecision*) and gravity writes itself into the fringes: atom gravimeters can sense a tunnel beneath a street, magma under a volcano, or navigate without GPS. AION — the project this work grew from — links them to hunt dark matter. Same drawing every time: split one wave, two paths, recombine, read the stripes.

**The sonification.** The camera reads the stripes; software measures their spacing, shape, clarity, and motion, and turns each into a voice of the sound. In science, interferometers listen to the universe. Here, we let one speak.

**The paradox (the hook to end on).** The fringes are disturbed by the faintest sound — and we're using them to *make* sound. The system hears its own voice, which ripples back and reshapes the fringes that made it. It can never settle. It's alive, in dialogue with itself, the room — and you: your footsteps are part of the score.

---

## 3. Vocabulary (for Q&A)

| Term | Meaning |
|---|---|
| Coherence | Waves locked in step — what lasers have and lightbulbs don't |
| Fringe | One stripe of the light/dark pattern |
| Fringe spacing | Distance between bright stripes — set by the *angle* between the recombined beams |
| Contrast / visibility | How deep the dark stripes are — how clean the interference is |
| Phase | Where a wave is in its cycle; interference is about the phase *difference* between paths |
| Path difference | The extra distance one beam travels; one wavelength of extra path = one full fringe of shift |

---

## 4. What Each Control Does (say-aloud versions)

- **Mirror tilt** → the *angle* between the two returning waves → fringe **spacing and direction**. More tilt = tighter stripes. The fringes only exist within ~a hundredth of a degree of alignment — that's why it feels so touchy.
- **Translation stage (micrometer)** → the *path-length difference* → fringes **march / rings breathe** (244 nm of travel per fringe), and on the millimetre scale, **contrast** fades and revives (see the laser-cavity demo).
- **The diverging lens** (−50 concave by the beamsplitter) → wavefront *curvature* → **rings instead of stripes**. Flat wavefronts can only differ by angle (stripes); curved ones differ by curvature (bullseye). The convex lens upstream just gathers the beam so less light is wasted.
- **The magnifier at the end** → image size only — no physics.

**The λ/2 intuition (worth saying properly):** the pattern repeats every full wavelength of *path* change. The mirror sits at the end of a round trip, so its motion counts double — step 10 cm toward your bathroom mirror and the gap to your reflection closes by 20 cm. Hence one fringe per 488/2 = **244 nm** of mirror travel. Rings don't come in fractions — each one born or swallowed at the centre is exactly 244 nm.

---

## 5. The Four Voices (audience explanations + demo each)

**Additive — "the pattern as a chord."** The software asks: what stripe-widths are present? Wide stripes = low notes, narrow = high notes, strength = loudness. The spectrum of the *image* becomes the spectrum of the *sound*. *Demo: solo it, tilt a mirror — squeeze the fringes and the chord climbs. Wash them out and it goes muffled.*

**Waveform — "what you see is what you hear."** The brightness curve across the pattern — up at every bright stripe, down at every dark one — *is* the shape of the sound wave, traced hundreds of times a second like a needle in a record groove. *Demo: solo it with the line-profile display on screen; adjust the mirror and watch/hear the same curve morph. The most "gettable" voice.*

**FM — "the sound of order and disorder."** This voice measures *messiness*. Clean, coherent fringes = an almost pure tone; turbulence and misalignment = twisting, growling complexity. You're hearing how close the two paths are to perfect agreement. *Demo: solo it clean, then hold a hand under one beam path — thermal air currents make it snarl. Remove; it settles.*

**Motion — "a Geiger counter for vibration."** It only hears *change*: when the fringes jump — a footstep, a knock — it fires a blip and a burst of noise, and makes the other voices tremble. *Demo: tap the table edge; each event fires. Every audible click was ~100 nanometres of real mirror motion.*

**The honesty gate.** One rule keeps it honest: no real fringes → no sound. The clearer the fringes, the louder it's allowed to sing — the volume is itself a measurement of coherence. *Demo (the money shot): block one arm mid-sound. The camera still sees plenty of light — but no interference, so: silence. Both paths, or nothing.*

---

## 6. Demo & Measurement Menu

Every item is a real measurement or real physics — nothing staged.

1. **Both paths or nothing** — block one arm: light remains, interference vanishes, sound stops.
2. **Stripes vs rings** — lift the diverging lens in/out: flat waves can only make stripes; curved waves make the bullseye.
3. **Measure the wavelength of light** — the headline measurement; full protocol below.
4. **Measure the wavelength by ear** — wind at a steady speed; the bullseye's centre throbs at f = 2v/λ.
5. **Measure the inside of the laser** — wind the stage: contrast dies, then *revives*, periodically. The laser emits a comb of wavelengths — all "488 nm" to the eye, a millionth of a percent apart, like a choir singing one note a few cents apart, beating. Revivals happen where the patterns re-agree. **Revival spacing ÷ 2 = the laser's internal cavity length.** The inside of a sealed device, measured with a thumbscrew — and this interferometer is the only instrument in the room sensitive enough to do it.
6. **The nanometre force gauge** — press the breadboard: fringes scroll in proportion to force (Hooke's law, live) and scroll back on release.
7. **The finger thermometer** — *touch*, don't press: a slow lingering drift from ~a hundredth of a degree of finger heat (aluminium expands 23 µm per metre per °C). Press = spring (instant, reversible); touch = thermometer (slow, lingering).
8. **See the air** — a hand, slow exhale, or unlit lighter's gas stream under one beam path: different refractive index, and the fringes swirl like heat haze. You are watching air. (Butane: tiny puffs, ventilated, nothing hot nearby.)
9. **The human seismometer** — participants jump/step at increasing distance: how far away can it feel you? (Doubles as tread-lightly calibration for the performance.)
10. **Find the table's resonance** — sweep a tone through the feedback speaker on the breadboard; the frequency where fringes dance hardest is the structure's resonant mode, measured with light.
11. **The breathing field** — collimated beam, tilt nulled: the whole pattern brightens and darkens as one. This is LIGO's operating condition — it stares at a dark fringe and waits for spacetime to break the cancellation. (No countable fringes → the honesty gate goes silent: the software refusing to fake it.)
12. **Close the loop** — raise the feedback gain until the system pulses on its own; back off and let it settle. The instrument in dialogue with itself.

### The wavelength protocol (two-person, ~5 minutes)

1. Set up the bullseye. Note the micrometer reading.
2. One person winds **exactly 5 divisions = 25 µm**, slowly and in one direction only (~one division per 15–20 s → 1–1.5 ring-collapses per second).
3. A second person films the bullseye's **centre**; the group counts collapse events from playback (countable at normal speed; slow-mo as backup).
4. **λ (nm) = 50,000 / N.** Expect N ≈ 102 → ~490 nm. Miscounting by 2 only shifts the answer ~1%.
5. Run twice (approach the start point from the same direction — backlash) and average.
6. **Count collapses at the centre, not total rings** — the total barely changes; as one ring dies at the centre, another slides in from the edge.

This is not a demo *of* the real method — it **is** the real method: Michelson expressed the metre in wavelengths this way in 1893 (Nobel 1907, America's first in the sciences); from 1960 the metre was *defined* as 1,650,763.73 wavelengths of krypton light; since 1983 it's defined by the speed of light — but national labs still realize it by counting fringes. For decades, the ruler of the world was an interference pattern.

---

## 7. Numbers Cheat-Sheet

| Fact | Number |
|---|---|
| Laser wavelength | 488 nm |
| Mirror travel per fringe/ring | **244 nm** (λ/2 — round trip doubles the motion) |
| One micrometer division (this stage) | 5 µm ≈ 20.5 rings |
| Wavelength formula (5 divisions) | **λ (nm) = 50,000 / N**, expect N ≈ 102 |
| Wavelength by ear | λ = 2v / f (5 µm/s → ~20 Hz throb) |
| Laser cavity length | revival spacing ÷ 2 |
| Alignment window for visible fringes | ~0.03° — a hundredth of a degree |
| Aluminium thermal expansion | 23 µm per metre per °C — a 0.01 °C touch = whole fringes |
| Audible fringe event | ~100 nm of mirror motion (~1/1000 hair width per footstep) |
| LIGO arms | 4 km, ~300 bounces → >1000 km effective; 40 kg mirrors |
| LIGO precision | ~10⁻¹⁹ m — 1/10,000 the width of a proton |
| First detection (GW150914) | black holes, 1.3 billion light-years, mirrors moved a few thousandths of a proton-width |
| LIGO's band | tens of Hz to a few kHz — the range of human hearing; scientists literally listen to the data |
| Comb spacing in the laser | ~a millionth of a percent of 488 nm — invisible to any other instrument in the room |
| Metre timeline | 1889 platinum bar → 1960 krypton wavelengths (interferometry) → 1983 speed of light |
