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

Phase 2a adds a worker-mode test: synthetic camera frames are fed through
the real FramePipeline driven by the AnalysisWorker thread for ~2 seconds,
asserting features flow with increasing meta.seq, a sane meta.pipeline_fps,
and that mixer.process() on live snapshots stays finite and non-silent.

Run from the repo root (or anywhere):  python scripts/smoke_test.py
Exit code 0 = PASS, 1 = FAIL.
"""

import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np

from sonifringe.analysis import FeatureBus, LineProfileAnalyzer, features_to_legacy
from sonifringe.audio.mixer import Mixer
from sonifringe.generator import InterferenceGenerator
from sonifringe.pipeline import FramePipeline, AnalysisWorker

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


class FakeCamera:
    """Minimal camera stand-in serving synthetic fringe frames (latest-wins).

    Frames are precomputed (a cycle of drifting phases) so serving them is
    cheap enough not to distort the worker's measured pipeline rate.
    """

    def __init__(self, rng, num_frames=30):
        self._frames = [make_fringe_frame(0.15 * i, rng) for i in range(num_frames)]
        self._i = 0

    def is_running(self):
        return True

    def get_frame(self):
        self._i = (self._i + 1) % len(self._frames)
        return self._frames[self._i]

    def get_frame_pretonal(self):
        return None  # no tonal-correction path in the fake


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

    # --- Worker mode (Phase 2a) --------------------------------------------
    print("\nWorker mode (FramePipeline + AnalysisWorker thread, ~2 s):")
    worker_rng = np.random.default_rng(7)
    worker_bus = FeatureBus()
    pipeline = FramePipeline(
        generator=InterferenceGenerator(FRAME_W, FRAME_H),
        camera=FakeCamera(worker_rng),
        analyzers=[LineProfileAnalyzer()],
        feature_bus=worker_bus,
    )
    pipeline.source_blend = 1.0  # full camera: synthetic frames drive analysis
    worker_mixer = Mixer(sample_rate=SAMPLE_RATE)
    worker = AnalysisWorker(pipeline, target_fps=60.0)
    worker.start()

    time.sleep(0.3)  # spin-up
    snap_early = worker_bus.snapshot()

    # Consume live snapshots at roughly audio-buffer rate for ~1.7 s
    rms_vals = []
    all_finite = True
    t_stop = time.monotonic() + 1.7
    while time.monotonic() < t_stop:
        data = features_to_legacy(worker_bus.snapshot())
        if data['fft'] is not None:
            out = worker_mixer.process(data, BLOCK_SIZE, SAMPLE_RATE)
            all_finite = all_finite and bool(np.all(np.isfinite(out)))
            rms_vals.append(float(np.sqrt(np.mean(out ** 2))))
        time.sleep(BLOCK_SIZE / SAMPLE_RATE)

    snap_late = worker_bus.snapshot()
    feature_age = time.monotonic() - snap_late.get('meta.time', 0.0)
    worker.stop()

    check("worker stopped cleanly", not worker.is_alive())
    seq_early = snap_early.get('meta.seq', 0)
    seq_late = snap_late.get('meta.seq', 0)
    check("meta.seq increasing", seq_late > seq_early > 0,
          f"seq {seq_early} -> {seq_late}")
    fps = snap_late.get('meta.pipeline_fps', 0.0)
    check("meta.pipeline_fps sane (20-80)", 20.0 <= fps <= 80.0, f"{fps:.1f} fps")
    ms = snap_late.get('meta.pipeline_ms', -1.0)
    check("meta.pipeline_ms sane (0-16 ms)", 0.0 < ms < 16.0, f"{ms:.2f} ms")
    check("meta.time fresh while running", feature_age < 0.5,
          f"age = {feature_age * 1000:.0f} ms")
    steady = float(np.mean(rms_vals[len(rms_vals) // 2:])) if rms_vals else 0.0
    check("worker-fed audio finite", all_finite)
    check("worker-fed audio non-silent (RMS > 1e-4)", steady > 1e-4,
          f"RMS = {steady:.4f}")
    full_missing = [n for n in EXPECTED_FEATURES if n not in snap_late]
    check("worker publishes all documented features", not full_missing,
          f"missing: {full_missing}" if full_missing else
          f"{len(snap_late)} features incl. meta.*")

    # --- Summary ------------------------------------------------------------
    print()
    if _failures:
        print(f"RESULT: FAIL ({len(_failures)} check(s) failed: {', '.join(_failures)})")
        return 1
    print("RESULT: PASS (all checks passed)")
    return 0


if __name__ == '__main__':
    sys.exit(main())
