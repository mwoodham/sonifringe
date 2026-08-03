"""
Pluggable pattern analyzers.

An Analyzer turns a captured frame and/or sampled line profile into a dict of
namespaced features (see `features.py` for the name schema). The video path
runs a list of analyzers each frame and publishes their merged output to the
FeatureBus. Phase 2 analyzers (polar 2D FFT, optical flow, Zernike wavefront)
plug in beside `LineProfileAnalyzer` without changing the plumbing.
"""

import numpy as np

from .fft import FFTAnalyzer


class Analyzer:
    """Minimal analyzer protocol.

    Subclasses implement `analyze(frame, line, context)` and return a dict of
    namespaced features. `frame` may be None for line-only analyzers; `line`
    may be None for frame-only analyzers. `context` is a dict for anything
    extra (e.g. a pre-tonal contrast line) and is extensible later.
    """

    def analyze(self, frame, line, context):
        raise NotImplementedError

    def reset(self):
        """Clear any temporal state (smoothing, previous-frame buffers)."""


class LineProfileAnalyzer(Analyzer):
    """Wraps the existing FFTAnalyzer plus frame-to-frame motion detection.

    Produces today's line-profile analysis under the v2 feature names. The
    FFTAnalyzer instance is composed (not replaced) so existing UI controls
    that adjust FFT size, window type and peak prominence keep working on
    the same object.
    """

    def __init__(self, fft_analyzer=None):
        self.fft_analyzer = fft_analyzer if fft_analyzer is not None else FFTAnalyzer()
        self._prev_line = None

    def analyze(self, frame, line, context):
        context = context or {}
        result = self.fft_analyzer.analyze(
            line, contrast_line=context.get('contrast_line'))

        # Motion: mean absolute frame-to-frame change of the line, 0-1
        # (same computation the app previously did inline in the video path).
        motion = 0.0
        if self._prev_line is not None and len(line) == len(self._prev_line):
            diff = np.abs(line.astype(float) - self._prev_line.astype(float))
            motion = float(np.mean(diff) / 255.0)
        self._prev_line = line.copy()

        fringe_peaks = result.get('fringe_peaks', np.array([], dtype=int))
        return {
            'line.profile': line,
            'fft.magnitudes': result['magnitudes'],
            'fft.phases': result['phases'],
            'fft.frequencies': result['frequencies'],
            'fft.dominant_bin': int(result['dominant_freq']),
            'fft.dominant_freq_norm': float(result['dominant_freq_norm']),
            'fft.spectral_centroid': float(result['spectral_centroid']),
            'fringe.spacing': float(result['fringe_spacing']),
            'fringe.contrast': float(result['contrast']),
            'fringe.peaks': fringe_peaks,
            'fringe.num_peaks': int(len(fringe_peaks)),
            'fringe.visibility': float(result['fringe_visibility']),
            'motion.amount': motion,
        }

    def reset(self):
        self._prev_line = None
