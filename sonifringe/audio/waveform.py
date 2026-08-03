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

        # NEW: Sub-oscillator for warmth/body
        self.sub_level = 0.0  # 0-1, mix level of sub
        self._target_sub_level = 0.0
        self.sub_octave = -1  # -1 = one octave below, -2 = two octaves below
        self.sub_phase = 0.0

        # NEW: Spread/detune for unison thickness
        self.spread = 0.0  # 0-1, amount of detuning
        self._target_spread = 0.0
        self.num_voices = 3  # Number of unison voices (1, 3, 5, 7)
        # Initialize voices with staggered phases to avoid volume changes when enabling spread
        self._voice_phases = np.array([0.0, 0.33, 0.67, 0.17, 0.5, 0.83, 0.25])
        self._detune_offsets = np.array([-1.0, 0.0, 1.0, -0.5, 0.5, -0.75, 0.75])  # Detune spread

        # NEW: Wave folding for harmonic richness
        self.fold_amount = 0.0  # 0 = no folding (pure waveform), 1 = max folding
        self._target_fold_amount = 0.0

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

    def _apply_wave_fold(self, signal, amount):
        """Apply wave folding to add harmonics."""
        if amount < 0.01:
            return signal
        # Scale signal to increase folding intensity
        gain = 1.0 + amount * 4.0  # Up to 5x gain before folding
        folded = signal * gain
        # Fold: repeatedly bounce off -1 and 1 boundaries
        # Using sine folding for smooth harmonic content
        folded = np.sin(folded * np.pi / 2)
        # Mix between original and folded
        return signal * (1 - amount) + folded * amount

    def _bandlimit(self, table, playback_rate):
        """Band-limit the wavetable for the current playback pitch (anti-aliasing).

        The line profile can contain high spatial-frequency noise (especially on a
        speckly, fringe-less frame); scanning it as a wavetable aliases that noise
        into a harsh inharmonic buzz. We keep only the table harmonics whose
        playback frequency stays below ~Nyquist, which also makes the table
        perfectly periodic (no per-cycle seam click).
        """
        n = len(table)
        max_freq = 0.45 * self.sample_rate  # a touch below Nyquist for headroom
        # Table harmonic k plays at k * playback_rate Hz.
        k_max = int(max_freq / max(playback_rate, 1.0))
        if k_max >= n // 2:
            return table  # nothing above Nyquist - already safe
        k_max = max(1, k_max)  # always keep the fundamental
        spec = np.fft.rfft(table)
        spec[k_max + 1:] = 0
        return np.fft.irfft(spec, n).astype(np.float32)

    def generate(self, num_samples):
        """Generate audio samples by scanning through wavetable (vectorized)."""
        # Morph wavetable smoothly
        self.wavetable += (self.target_wavetable - self.wavetable) * self.morph_rate

        # Smooth parameters per-buffer
        smooth = 0.1
        self.harmonics += (self._target_harmonics - self.harmonics) * smooth
        self.brightness += (self._target_brightness - self.brightness) * smooth
        self.frequency += (self.target_frequency - self.frequency) * smooth
        self.sub_level += (self._target_sub_level - self.sub_level) * smooth
        self.spread += (self._target_spread - self.spread) * smooth
        self.fold_amount += (self._target_fold_amount - self.fold_amount) * smooth

        # Apply octave and detune to get effective frequency
        effective_freq = self.frequency * (2.0 ** self.octave) * (2 ** (self.detune / 1200))

        # Phase increment per sample (with harmonics/cycles multiplier)
        phase_increment = (effective_freq * self.harmonics) / self.sample_rate

        # Band-limited copy of the table for aliasing-free playback at this pitch.
        play_table = self._bandlimit(self.wavetable, effective_freq * self.harmonics)

        # Generate time array
        t = np.arange(num_samples)

        # === Single voice (pure waveform mode) ===
        phases = (self.phase + phase_increment * t) % 1.0
        positions = phases * self.wavetable_size
        indices = positions.astype(int)
        fracs = positions - indices
        idx0 = indices % self.wavetable_size
        idx1 = (indices + 1) % self.wavetable_size
        single_output = play_table[idx0] * (1 - fracs) + play_table[idx1] * fracs

        # Update main phase
        self.phase = (self.phase + phase_increment * num_samples) % 1.0

        # === Multi-voice (spread/unison mode) ===
        if self.spread > 0.001:
            multi_output = np.zeros(num_samples, dtype=np.float32)
            voices_to_use = min(self.num_voices, 7)

            for v in range(voices_to_use):
                detune_cents = self._detune_offsets[v] * self.spread * 50
                voice_freq = effective_freq * (2 ** (detune_cents / 1200))
                voice_phase_inc = (voice_freq * self.harmonics) / self.sample_rate

                voice_phases = (self._voice_phases[v] + voice_phase_inc * t) % 1.0

                positions = voice_phases * self.wavetable_size
                indices = positions.astype(int)
                fracs = positions - indices
                idx0 = indices % self.wavetable_size
                idx1 = (indices + 1) % self.wavetable_size
                voice_output = play_table[idx0] * (1 - fracs) + play_table[idx1] * fracs

                multi_output += voice_output
                self._voice_phases[v] = (self._voice_phases[v] + voice_phase_inc * num_samples) % 1.0

            multi_output /= voices_to_use

            # Crossfade: spread controls mix (0 = pure single, 1 = pure multi)
            # Use smoothed spread value for click-free transitions
            mix = min(self.spread * 2, 1.0)  # Reach full multi-voice by spread=0.5
            output = single_output * (1 - mix) + multi_output * mix
        else:
            output = single_output
            # Keep multi-voice phases synced to main phase when not in use
            # so they're ready when spread is enabled
            self._voice_phases[:] = self.phase

        # Apply wave folding
        output = self._apply_wave_fold(output, self.fold_amount)

        # Add sub-oscillator
        if self.sub_level > 0.01:
            sub_freq = effective_freq * (2.0 ** self.sub_octave)
            sub_freq = max(20.0, min(sub_freq, 200.0))  # Clamp to useful range
            sub_phase_inc = 2 * np.pi * sub_freq / self.sample_rate
            sub_phases = self.sub_phase + sub_phase_inc * t
            sub_osc = np.sin(sub_phases) * self.sub_level
            self.sub_phase = (self.sub_phase + sub_phase_inc * num_samples) % (2 * np.pi)
            output += sub_osc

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

        # Scale output to prevent clipping when mixing
        output *= 0.5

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

    def set_sub_level(self, value):
        """Set sub-oscillator level (0 = off, 1 = full)."""
        self._target_sub_level = np.clip(value, 0.0, 1.0)

    def set_sub_octave(self, octave):
        """Set sub-oscillator octave (-1 = one below, -2 = two below)."""
        self.sub_octave = int(np.clip(octave, -2, -1))

    def set_spread(self, value):
        """Set unison spread/detune amount (0 = unison, 1 = wide)."""
        self._target_spread = np.clip(value, 0.0, 1.0)

    def set_num_voices(self, num):
        """Set number of unison voices (1, 3, 5, or 7)."""
        valid_voices = [1, 3, 5, 7]
        self.num_voices = min(valid_voices, key=lambda x: abs(x - num))

    def set_fold_amount(self, value):
        """Set wave folding amount (0 = pure waveform, 1 = max folding)."""
        self._target_fold_amount = np.clip(value, 0.0, 1.0)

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
        # Reset new parameters
        self.sub_level = 0.0
        self._target_sub_level = 0.0
        self.sub_phase = 0.0
        self.spread = 0.0
        self._target_spread = 0.0
        self._voice_phases = np.array([0.0, 0.33, 0.67, 0.17, 0.5, 0.83, 0.25])
        self.fold_amount = 0.0
        self._target_fold_amount = 0.0
