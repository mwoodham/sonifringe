#!/usr/bin/env python3
"""
Headless regression smoke test for the v2 feature bus (no camera, no audio
device, no Qt).

Synthesizes a fringe-like frame/line, runs the Phase 1 pipeline
    LineProfileAnalyzer -> FeatureBus -> Mixer.process()
for ~20 audio buffers and checks that the output is finite and non-silent
and that the published features carry the documented names with sane values.
Also runs a fringe-less (flat + noise) frame and checks the analysis reports
fewer than 2 peaks - the condition under which the engine's fringe gate
holds silence.

Run from the repo root (or anywhere):  python scripts/smoke_test.py
Exit code 0 = PASS, 1 = FAIL.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np

from sonifringe.analysis import FeatureBus, LineProfileAnalyzer, features_to_legacy
from sonifringe.audio.mixer import Mixer

SAMPLE_RATE = 48000
BLOCK_SIZE = 2048
NUM_BUFFERS = 20
FRAME_W, FRAME_H = 1280, 720
FRINGE_PERIOD_PX = 40.0  # known spatial frequency: 32 fringes across the frame

EXPECTED_FEATURES = [
    'line.profile',
    'fft.magnitudes',
    'fft.phases',
    'fft.frequencies',
    'fft.dominant_bin',
    'fft.dominant_freq_norm',
    'fft.spectral_centroid',
    'fringe.spacing',
    'fringe.contrast',
    'fringe.peaks',
    'fringe.num_peaks',
    'fringe.visibility',
    'motion.amount',
]

_failures = []


def check(name, condition, detail=""):
    status = "ok  " if condition else "FAIL"
    print(f"  [{status}] {name}" + (f"  ({detail})" if detail else ""))
    if not condition:
        _failures.append(name)


def make_fringe_frame(phase, rng):
    """Sinusoidal fringe pattern of known period + mild noise, 8-bit range."""
    x = np.arange(FRAME_W)
    row = 127.0 + 100.0 * np.sin(2 * np.pi * x / FRINGE_PERIOD_PX + phase)
    frame = np.tile(row, (FRAME_H, 1))
    frame += rng.normal(0.0, 3.0, frame.shape)
    return np.clip(frame, 0, 255).astype(np.uint8)


def make_flat_frame(rng):
    """Fringe-less field: flat brightness + mild noise, 8-bit range."""
    frame = np.full((FRAME_H, FRAME_W), 128.0) + rng.normal(0.0, 3.0, (FRAME_H, FRAME_W))
    return np.clip(frame, 0, 255).astype(np.uint8)


def main():
    rng = np.random.default_rng(42)

    print("== SoniFringe v2 smoke test ==\n")
    print(f"Pipeline: LineProfileAnalyzer -> FeatureBus -> Mixer.process() "
          f"({NUM_BUFFERS} x {BLOCK_SIZE} samples @ {SAMPLE_RATE} Hz)\n")

    # --- Fringe pattern run -------------------------------------------------
    print("Fringe frame (sinusoid, period %.0f px + noise):" % FRINGE_PERIOD_PX)
    analyzer = LineProfileAnalyzer()
    bus = FeatureBus()
    mixer = Mixer(sample_rate=SAMPLE_RATE)

    buffer_rms = []
    features = None
    for i in range(NUM_BUFFERS):
        # Drift the fringe phase a little each frame -> realistic motion signal
        frame = make_fringe_frame(phase=0.15 * i, rng=rng)
        line = frame[FRAME_H // 2, :]
        features = analyzer.analyze(frame, line, {})
        bus.publish(features)

        data = features_to_legacy(bus.snapshot())
        out = mixer.process(data, BLOCK_SIZE, SAMPLE_RATE)

        check_ok = np.all(np.isfinite(out))
        if not check_ok:
            check(f"buffer {i} finite", False)
            break
        buffer_rms.append(float(np.sqrt(np.mean(out ** 2))))
    else:
        check("all buffers finite", True)

    # Skip the first half while synth envelopes/smoothing ramp up
    steady_rms = float(np.mean(buffer_rms[NUM_BUFFERS // 2:])) if buffer_rms else 0.0
    check("output non-silent (steady-state RMS > 1e-4)",
          steady_rms > 1e-4, f"RMS = {steady_rms:.4f}")

    snapshot = bus.snapshot()
    missing = [n for n in EXPECTED_FEATURES if n not in snapshot]
    check("all documented feature names published",
          not missing, f"missing: {missing}" if missing else f"{len(snapshot)} features")

    num_peaks = snapshot.get('fringe.num_peaks', 0)
    contrast = snapshot.get('fringe.contrast', -1.0)
    spacing = snapshot.get('fringe.spacing', 0.0)
    motion = snapshot.get('motion.amount', -1.0)
    check("fringe.num_peaks >= 2", num_peaks >= 2, f"num_peaks = {num_peaks}")
    check("0 < fringe.contrast <= 1", 0.0 < contrast <= 1.0, f"contrast = {contrast:.3f}")
    check("fringe.spacing near known period",
          0.5 * FRINGE_PERIOD_PX < spacing < 2.0 * FRINGE_PERIOD_PX,
          f"spacing = {spacing:.1f} px (true period {FRINGE_PERIOD_PX:.0f} px)")
    check("motion.amount registered (> 0)", motion > 0.0, f"motion = {motion:.4f}")

    # --- Fringe-less (flat) run --------------------------------------------
    print("\nFlat frame (no fringes, brightness + noise):")
    flat_analyzer = LineProfileAnalyzer()
    flat_features = None
    for i in range(5):
        frame = make_flat_frame(rng)
        line = frame[FRAME_H // 2, :]
        flat_features = flat_analyzer.analyze(frame, line, {})
    check("fringe.num_peaks < 2 (fringe gate would close)",
          flat_features['fringe.num_peaks'] < 2,
          f"num_peaks = {flat_features['fringe.num_peaks']}")

    # --- Summary ------------------------------------------------------------
    print()
    if _failures:
        print(f"RESULT: FAIL ({len(_failures)} check(s) failed: {', '.join(_failures)})")
        return 1
    print("RESULT: PASS (all checks passed)")
    return 0


if __name__ == '__main__':
    sys.exit(main())
