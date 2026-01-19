"""
Waveform Synthesis
The line profile becomes the audio waveform directly.
What you see is what you hear.
"""

import numpy as np
from scipy import signal


class WaveformSynth:
    """
    Wavetable synthesizer using the interference line profile as the waveform.
    The visual pattern literally becomes the sound.
    """

    def __init__(self, sample_rate=48000):
        self.sample_rate = sample_rate

        # Wavetable
        self.wavetable = np.zeros(512)
        self.wavetable_size = 512
        self.target_wavetable = np.zeros(512)

        # Playback
        self.phase = 0.0
        self.frequency = 220.0  # Base frequency
        self.target_frequency = 220.0  # For portamento
        self.auto_frequency = False  # Disabled - pitch controlled by octave only

        # Smoothing for wavetable morphing
        self.morph_rate = 0.1

        # Tone controls
        self.octave = 0  # -2 to +2
        self.detune = 0.0  # cents

        # NEW: Brightness control (low-pass filter)
        self.brightness = 1.0  # 0.0 = dark/muffled, 1.0 = bright/full
        self._target_brightness = 1.0
        self._filter_state = 0.0

        # NEW: Wavetable smoothing (before playback)
        self.smoothing = 0.0  # 0.0 = raw, 1.0 = heavily smoothed

        # NEW: Harmonics multiplier (cycles through wavetable)
        self.harmonics = 1.0  # 1.0 = fundamental, 2.0 = octave up, etc.
        self._target_harmonics = 1.0

        # Parameter smoothing rate (for smooth preset transitions)
        self._param_smoothing = 0.02  # Per-sample smoothing coefficient

        # NEW: Portamento (pitch glide time)
        self.portamento = 0.0  # 0.0 = instant, 1.0 = slow glide

        # NEW: Interpolation mode
        self.interpolation = 'linear'  # 'none', 'linear', 'cubic'

        # Anti-aliasing
        self.oversample = 2

    def update(self, line_data=None, fft_data=None):
        """Update wavetable from line data and optionally frequency from FFT."""
        if line_data is not None:
            # Normalize line data to -1 to 1
            line = line_data.astype(float)
            if line.max() > line.min():
                line = (line - line.min()) / (line.max() - line.min())
                line = line * 2 - 1  # Scale to -1 to 1
            else:
                line = np.zeros_like(line)

            # Apply wavetable smoothing if enabled
            if self.smoothing > 0:
                # Use circular convolution for seamless looping wavetable
                kernel_size = int(3 + self.smoothing * 20)
                if kernel_size % 2 == 0:
                    kernel_size += 1
                kernel = np.ones(kernel_size) / kernel_size
                # Wrap signal at edges for circular convolution
                pad = kernel_size // 2
                padded = np.concatenate([line[-pad:], line, line[:pad]])
                smoothed = np.convolve(padded, kernel, mode='valid')
                line = smoothed[:len(line)]

            # Resample to wavetable size
            if len(line) != self.wavetable_size:
                self.target_wavetable = np.interp(
                    np.linspace(0, len(line) - 1, self.wavetable_size),
                    np.arange(len(line)),
                    line
                )
            else:
                self.target_wavetable = line.copy()

        # Auto-frequency from dominant FFT component
        # Note: octave and detune are applied in generate() so they work in all modes
        if self.auto_frequency and fft_data is not None:
            dominant = fft_data.get('dominant_freq', 10)
            # Map spatial frequency to audio frequency
            # Higher spatial freq = higher pitch
            new_freq = 55 + dominant * 8  # Rough mapping
            self.target_frequency = new_freq

    def generate(self, num_samples):
        """Generate audio samples by scanning through wavetable (vectorized)."""
        # Morph wavetable smoothly
        self.wavetable += (self.target_wavetable - self.wavetable) * self.morph_rate

        # Smooth parameters per-buffer
        smooth = 0.1
        self.harmonics += (self._target_harmonics - self.harmonics) * smooth
        self.brightness += (self._target_brightness - self.brightness) * smooth
        self.frequency += (self.target_frequency - self.frequency) * smooth

        # Apply octave and detune to get effective frequency
        effective_freq = self.frequency * (2.0 ** self.octave) * (2 ** (self.detune / 1200))

        # Phase increment per sample (with harmonics/cycles multiplier)
        phase_increment = (effective_freq * self.harmonics) / self.sample_rate

        # Generate phase array for all samples
        t = np.arange(num_samples)
        phases = (self.phase + phase_increment * t) % 1.0

        # Wavetable positions
        positions = phases * self.wavetable_size
        indices = positions.astype(int)
        fracs = positions - indices

        # Linear interpolation (vectorized)
        idx0 = indices % self.wavetable_size
        idx1 = (indices + 1) % self.wavetable_size
        output = self.wavetable[idx0] * (1 - fracs) + self.wavetable[idx1] * fracs

        # Update phase for next buffer
        self.phase = (self.phase + phase_increment * num_samples) % 1.0

        # Apply brightness filter (vectorized one-pole low-pass using scipy)
        if self.brightness < 1.0:
            cutoff = 200 + self.brightness * 10000
            # One-pole filter coefficient
            alpha = np.exp(-2 * np.pi * cutoff / self.sample_rate)
            # Use lfilter for efficient IIR filtering
            from scipy.signal import lfilter
            b = [1 - alpha]
            a = [1, -alpha]
            output, zf = lfilter(b, a, output, zi=[self._filter_state])
            self._filter_state = zf[0]

        return output.astype(np.float32)

    def set_frequency(self, freq):
        """Set base frequency (will glide if portamento is enabled)."""
        self.auto_frequency = False
        self.target_frequency = freq
        # Don't set self.frequency directly - let portamento handle the glide

    def set_auto_frequency(self, enabled):
        """Enable/disable automatic frequency detection."""
        self.auto_frequency = bool(enabled)

    def set_octave(self, octave):
        """Set octave shift (-3 to +3)."""
        self.octave = np.clip(octave, -3, 3)

    def set_brightness(self, value):
        """Set brightness/filter (0.0 = dark, 1.0 = bright)."""
        self._target_brightness = np.clip(value, 0.0, 1.0)

    def set_smoothing(self, value):
        """Set wavetable smoothing (0.0 = raw, 1.0 = smooth)."""
        self.smoothing = np.clip(value, 0.0, 1.0)

    def set_harmonics(self, value):
        """Set harmonics multiplier (1.0 = fundamental, 2.0+ = higher harmonics)."""
        self._target_harmonics = np.clip(value, 0.5, 8.0)

    def set_portamento(self, value):
        """Set portamento/glide time (0.0 = instant, 1.0 = slow)."""
        self.portamento = np.clip(value, 0.0, 1.0)

    def set_interpolation(self, mode):
        """Set interpolation mode: 'none', 'linear', or 'cubic'."""
        if mode in ('none', 'linear', 'cubic'):
            self.interpolation = mode

    def set_morph_rate(self, rate):
        """Set wavetable morph rate (how quickly it adapts to new patterns)."""
        self.morph_rate = np.clip(rate, 0.01, 1.0)

    def sync_to_fundamental(self, freq, octave_offset=0):
        """
        Sync to a global fundamental frequency.
        Disables auto-frequency and sets fixed pitch.

        Args:
            freq: Base fundamental frequency in Hz
            octave_offset: Octave shift (-2 to +2)
        """
        synced_freq = freq * (2.0 ** octave_offset)
        synced_freq = np.clip(synced_freq, 20, 2000)
        self.auto_frequency = False
        self.target_frequency = synced_freq

    def unsync(self):
        """
        Unsync from global fundamental.
        Frequency remains at current value (no auto-frequency).
        """
        pass  # Keep current frequency

    def reset(self):
        """Reset synth state."""
        self.phase = 0.0
        self.frequency = 220.0
        self.target_frequency = 220.0
        self.wavetable = np.zeros(self.wavetable_size)
        self.target_wavetable = np.zeros(self.wavetable_size)
        self._filter_state = 0.0
        self.harmonics = 1.0
        self._target_harmonics = 1.0
        self.brightness = 1.0
        self._target_brightness = 1.0
