"""
Audio Utilities
Shared functions for waveform generation and pitch mapping.
"""

import numpy as np


def generate_waveform(phases, waveform_type='sine'):
    """
    Generate waveform samples from phase array.

    Works with both 1D and 2D phase arrays (for vectorized oscillator banks).

    Args:
        phases: numpy array of phase values (radians)
        waveform_type: 'sine', 'triangle', 'saw', or 'square'

    Returns:
        numpy array of waveform samples (-1 to 1)
    """
    if waveform_type == 'sine':
        return np.sin(phases)
    elif waveform_type == 'triangle':
        # Triangle wave: 2 * |2 * (t mod 1) - 1| - 1
        normalized = (phases / (2 * np.pi)) % 1.0
        return 2.0 * np.abs(2.0 * normalized - 1.0) - 1.0
    elif waveform_type == 'saw':
        # Sawtooth wave: 2 * (t mod 1) - 1
        normalized = (phases / (2 * np.pi)) % 1.0
        return 2.0 * normalized - 1.0
    elif waveform_type == 'square':
        # Square wave: sign of sine
        return np.sign(np.sin(phases))
    else:
        # Default to sine
        return np.sin(phases)


class PitchSpacingMixin:
    """
    Mixin class providing fringe-spacing to pitch mapping.

    Add this to synth classes that need spacing->pitch functionality.
    Requires the following attributes to be set:
        _spacing_min, _spacing_max: Expected fringe spacing range (pixels)
        _pitch_min, _pitch_max: Output pitch range (Hz)
    """

    # Default spacing range (can be overridden)
    _spacing_min = 10.0    # Narrow fringes (pixels) -> high pitch
    _spacing_max = 150.0   # Wide fringes (pixels) -> low pitch

    # Default pitch range (can be overridden)
    _pitch_min = 55.0      # Hz (A1) for wide fringes
    _pitch_max = 440.0     # Hz (A4) for narrow fringes

    def calculate_pitch_from_spacing(self, spacing_pixels):
        """
        Calculate pitch from fringe spacing.

        Uses logarithmic mapping:
        - Narrow fringes -> high pitch
        - Wide fringes -> low pitch

        Args:
            spacing_pixels: Measured fringe spacing in pixels

        Returns:
            Pitch in Hz
        """
        # Clamp spacing to expected range
        spacing = np.clip(spacing_pixels, self._spacing_min, self._spacing_max)

        # Logarithmic mapping: spacing -> pitch (inverse relationship)
        log_spacing = np.log(spacing)
        log_spacing_min = np.log(self._spacing_min)
        log_spacing_max = np.log(self._spacing_max)

        # Normalize to 0-1 (inverted: small spacing = 1, large spacing = 0)
        t = 1.0 - (log_spacing - log_spacing_min) / (log_spacing_max - log_spacing_min)

        # Map to pitch range (logarithmic)
        log_pitch_min = np.log(self._pitch_min)
        log_pitch_max = np.log(self._pitch_max)
        pitch = np.exp(log_pitch_min + t * (log_pitch_max - log_pitch_min))

        return pitch

    def set_pitch_range(self, pitch_min, pitch_max):
        """Set the pitch range for spacing-to-pitch mapping."""
        self._pitch_min = max(20.0, float(pitch_min))
        self._pitch_max = min(2000.0, float(pitch_max))
        # Ensure min < max
        if self._pitch_min >= self._pitch_max:
            self._pitch_max = self._pitch_min + 50.0

    def set_spacing_range(self, spacing_min, spacing_max):
        """Set the expected fringe spacing range in pixels."""
        self._spacing_min = max(1.0, float(spacing_min))
        self._spacing_max = float(spacing_max)
        # Ensure min < max
        if self._spacing_min >= self._spacing_max:
            self._spacing_max = self._spacing_min + 10.0


# Frequency clamping constants for consistency across synths
MIN_FREQUENCY = 20.0
MAX_FREQUENCY_ADDITIVE = 500.0
MAX_FREQUENCY_FM = 2000.0
MAX_FREQUENCY_MOTION = 2000.0
MAX_FREQUENCY_WAVEFORM = 2000.0
