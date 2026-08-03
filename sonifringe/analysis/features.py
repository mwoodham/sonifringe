"""
Feature Bus
Thread-safe store of named analysis features shared between the video
(analysis) thread and the audio thread.

Analyzers publish flat, namespaced feature names; consumers read a cheap
snapshot. Arrays are deep-copied once at publish time (video thread) and
treated as immutable afterwards, so `snapshot()` only needs a shallow dict
copy - cheap enough for the real-time audio callback.

Feature name schema (flat strings, `<namespace>.<name>`):

    line.profile            1D intensity array of the sampled line
    fft.magnitudes          normalized FFT magnitude spectrum (0-1)
    fft.phases              FFT phase spectrum
    fft.frequencies         normalized frequency bins (0 to 0.5)
    fft.dominant_bin        index of the dominant (non-DC) frequency bin
    fft.dominant_freq_norm  normalized frequency of the dominant bin
    fft.spectral_centroid   magnitude-weighted average frequency
    fringe.spacing          measured fringe spacing in pixels (smoothed)
    fringe.contrast         Michelson fringe contrast/visibility, 0-1 (smoothed)
    fringe.peaks            detected fringe peak positions (pixel indices)
    fringe.num_peaks        number of detected fringe peaks
    fringe.visibility       spectral fringe purity, 0-1 (smoothed)
    motion.amount           mean frame-to-frame line change, 0-1

New analyzers (Phase 2+) add their own namespaces (e.g. `flow.*`,
`zernike.*`, `polar.*`) without touching existing consumers.
"""

from threading import Lock

import numpy as np


class FeatureBus:
    """Thread-safe named-feature store bridging analysis and audio threads."""

    def __init__(self):
        self._lock = Lock()
        self._features = {}

    def publish(self, features):
        """Merge a dict of features into the bus (called from the video thread).

        Numpy arrays are copied here, on the publishing side, so readers can
        treat every value in a snapshot as immutable and never need to copy.
        """
        copied = {
            name: value.copy() if isinstance(value, np.ndarray) else value
            for name, value in features.items()
        }
        with self._lock:
            self._features.update(copied)

    def snapshot(self):
        """Return a shallow copy of all features (safe for the audio callback).

        The dict itself is copied so concurrent publishes can't mutate it
        mid-read; the values are shared but immutable-by-convention (arrays
        were already copied at publish time).
        """
        with self._lock:
            return dict(self._features)

    def get(self, name, default=None):
        """Return a single feature value (or default if not yet published)."""
        with self._lock:
            return self._features.get(name, default)

    def clear(self):
        """Remove all features (e.g. when the analysis source changes)."""
        with self._lock:
            self._features.clear()


def features_to_legacy(features):
    """Assemble the legacy `{'fft', 'line', 'motion'}` data dict from a
    feature snapshot.

    Keeps the existing Mixer/synth dispatch and the engine's signal/fringe
    gates working unchanged during the v2 migration. `'fft'` is None until
    FFT features have been published (consumers check for that), matching
    the pre-bus AudioEngine behavior. Defaults mirror the old
    `AudioEngine.set_fft_data` fallbacks.
    """
    if 'fft.magnitudes' in features:
        fft = {
            'magnitudes': features['fft.magnitudes'],
            'phases': features.get('fft.phases'),
            'fringe_spacing': features.get('fringe.spacing', 30.0),
            'contrast': features.get('fringe.contrast', 0.5),
            'num_peaks': features.get('fringe.num_peaks', 0),
            'dominant_freq': features.get('fft.dominant_bin', 0),
            'dominant_freq_norm': features.get('fft.dominant_freq_norm', 0.1),
            'spectral_centroid': features.get('fft.spectral_centroid', 0.0),
        }
    else:
        fft = None
    return {
        'fft': fft,
        'line': features.get('line.profile'),
        'motion': features.get('motion.amount', 0.0),
    }
