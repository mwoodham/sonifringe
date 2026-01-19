"""
FM Synthesis
Pattern irregularity and chaos drive modulation depth.
Clean fringes = pure tones, messy = rich harmonics.
"""

import numpy as np


class FMSynth:
    """
    FM synthesizer where pattern characteristics modulate the sound.
    Irregularity in the interference pattern creates timbral complexity.
    """

    def __init__(self, sample_rate=48000):
        self.sample_rate = sample_rate

        # Carrier oscillator
        self.carrier_freq = 220.0
        self.target_carrier_freq = 220.0  # For portamento
        self.carrier_phase = 0.0
        self.auto_carrier_freq = False  # Disabled - carrier set manually or via global tuning

        # Modulator oscillator
        self.mod_ratio = 2.0  # Modulator freq = carrier * ratio
        self._target_mod_ratio = 2.0
        self.mod_phase = 0.0

        # Modulation depth (driven by pattern chaos)
        self.mod_index = 0.0
        self.target_mod_index = 0.0
        self.max_mod_index = 10.0
        self._target_max_mod_index = 10.0

        # Chaos measurement (from pattern)
        self.chaos = 0.0
        self.chaos_smoothing = 0.1  # How quickly FM responds to pattern changes

        # Additional modulators
        self.feedback = 0.0  # Self-modulation (0-1)
        self._target_feedback = 0.0

        # NEW: Modulator waveform
        self.mod_waveform = 'sine'  # 'sine', 'triangle', 'saw', 'square'

        # NEW: Second operator (modulator 2 -> modulator 1 -> carrier)
        self.op2_enabled = False
        self.op2_ratio = 3.0  # Ratio relative to carrier
        self._target_op2_ratio = 3.0
        self.op2_amount = 0.5  # How much op2 modulates op1
        self._target_op2_amount = 0.5
        self.op2_phase = 0.0

        # Parameter smoothing rate
        self._param_smoothing = 0.02

        # NEW: Carrier waveform
        self.carrier_waveform = 'sine'

        # NEW: Portamento for carrier frequency
        self.portamento = 0.0

        # Envelope
        self.amplitude = 1.0

        # NEW: Intuitive mapping options
        self.pitch_follows_spacing = False  # When True, fringe spacing controls carrier pitch

        # Spacing-to-pitch mapping parameters (same as additive for consistency)
        self._spacing_min = 10.0   # Narrow fringes (pixels) → high pitch
        self._spacing_max = 150.0  # Wide fringes (pixels) → low pitch
        self._pitch_min = 55.0     # Hz (A1) for wide fringes
        self._pitch_max = 440.0    # Hz (A4) for narrow fringes

    def update(self, fft_data=None, line_data=None):
        """Update FM parameters from pattern analysis."""
        if fft_data is not None:
            # Use dominant spatial frequency for carrier pitch
            if self.auto_carrier_freq:
                # dominant_freq_norm is 0-0.5, maps directly to fringe spacing
                # Wider fringes = lower spatial freq = lower pitch
                dominant = fft_data.get('dominant_freq_norm', 0.1)
                # Map to wide pitch range: 55 Hz (A1) to 880 Hz (A5) - 4 octaves
                self.target_carrier_freq = 55 + dominant * 1650

            # Calculate "chaos" from FFT - how spread out the energy is
            magnitudes = fft_data.get('magnitudes', np.zeros(64))
            if len(magnitudes) > 0 and magnitudes.sum() > 0:
                # Spectral flatness - higher = more noise-like (0-1 range)
                geo_mean = np.exp(np.mean(np.log(magnitudes + 1e-10)))
                arith_mean = np.mean(magnitudes) + 1e-10
                flatness = geo_mean / arith_mean

                # Spectral spread - how spread out the energy is
                freqs = np.linspace(0, 1, len(magnitudes))
                centroid = np.sum(freqs * magnitudes) / (magnitudes.sum() + 1e-10)
                spread = np.sqrt(np.sum(((freqs - centroid) ** 2) * magnitudes) / (magnitudes.sum() + 1e-10))

                # Peak ratio - how dominant is the main peak vs others
                sorted_mags = np.sort(magnitudes)[::-1]
                if sorted_mags[0] > 0:
                    peak_ratio = 1.0 - (sorted_mags[0] / (sorted_mags[:5].sum() + 1e-10))
                else:
                    peak_ratio = 0.0

                # Combine into chaos metric (boosted for more drama)
                # Clean fringes: low flatness, low spread, low peak_ratio → low chaos
                # Messy patterns: high flatness, high spread, high peak_ratio → high chaos
                raw_chaos = flatness * 1.5 + spread * 4.0 + peak_ratio * 0.5
                self.chaos = np.clip(raw_chaos, 0, 1)

        if line_data is not None:
            # Additional chaos from line variance
            line = line_data.astype(float)
            if len(line) > 0:
                # High frequency content in the line = more chaos
                diff = np.diff(line)
                hf_energy = np.std(diff) / (np.std(line) + 1e-10)
                # Boost HF contribution for more dramatic response
                hf_chaos = np.clip(hf_energy * 2.0, 0, 1)
                self.chaos = self.chaos * 0.6 + hf_chaos * 0.4

        # Map chaos to modulation index
        self.target_mod_index = self.chaos * self.max_mod_index

        # Intuitive mapping: pitch follows fringe spacing
        if self.pitch_follows_spacing and fft_data is not None:
            spacing = fft_data.get('fringe_spacing', 30.0)
            self._update_pitch_from_spacing(spacing)

    def _update_pitch_from_spacing(self, spacing_pixels):
        """
        Update carrier pitch based on fringe spacing.
        Narrow fringes = high pitch, wide fringes = low pitch.
        """
        # Clamp spacing to expected range
        spacing = np.clip(spacing_pixels, self._spacing_min, self._spacing_max)

        # Logarithmic mapping: spacing → pitch (inverse relationship)
        log_spacing = np.log(spacing)
        log_spacing_min = np.log(self._spacing_min)
        log_spacing_max = np.log(self._spacing_max)

        # Normalize to 0-1 (inverted: small spacing = 1, large spacing = 0)
        t = 1.0 - (log_spacing - log_spacing_min) / (log_spacing_max - log_spacing_min)

        # Map to pitch range (logarithmic)
        log_pitch_min = np.log(self._pitch_min)
        log_pitch_max = np.log(self._pitch_max)
        pitch = np.exp(log_pitch_min + t * (log_pitch_max - log_pitch_min))

        # Update target carrier frequency
        self.target_carrier_freq = pitch

    def set_pitch_follows_spacing(self, enabled):
        """Enable/disable pitch-follows-spacing mode."""
        self.pitch_follows_spacing = bool(enabled)

    def set_pitch_range(self, pitch_min, pitch_max):
        """Set the pitch range for spacing-to-pitch mapping."""
        self._pitch_min = max(20.0, float(pitch_min))
        self._pitch_max = min(2000.0, float(pitch_max))
        # Ensure min < max
        if self._pitch_min >= self._pitch_max:
            self._pitch_max = self._pitch_min + 50.0

    def _generate_waveform(self, phase, waveform):
        """Generate sample for given waveform type."""
        if waveform == 'sine':
            return np.sin(phase)
        elif waveform == 'triangle':
            return 2.0 * np.abs(2.0 * (phase / (2 * np.pi) % 1.0) - 1.0) - 1.0
        elif waveform == 'saw':
            return 2.0 * (phase / (2 * np.pi) % 1.0) - 1.0
        elif waveform == 'square':
            return 1.0 if np.sin(phase) > 0 else -1.0
        return np.sin(phase)

    def generate(self, num_samples):
        """Generate FM synthesis audio (vectorized for performance)."""
        # Smooth parameters per-buffer (not per-sample - much faster)
        smooth = 0.1
        self.mod_ratio += (self._target_mod_ratio - self.mod_ratio) * smooth
        self.feedback += (self._target_feedback - self.feedback) * smooth
        self.max_mod_index += (self._target_max_mod_index - self.max_mod_index) * smooth
        self.op2_ratio += (self._target_op2_ratio - self.op2_ratio) * smooth
        self.op2_amount += (self._target_op2_amount - self.op2_amount) * smooth
        # Faster pitch tracking when pitch follows spacing
        pitch_smooth = 0.3 if self.pitch_follows_spacing else smooth
        self.carrier_freq += (self.target_carrier_freq - self.carrier_freq) * pitch_smooth
        self.mod_index += (self.target_mod_index - self.mod_index) * self.chaos_smoothing

        # Pre-calculate phase increments
        carrier_phase_inc = 2 * np.pi * self.carrier_freq / self.sample_rate
        mod_phase_inc = 2 * np.pi * (self.carrier_freq * self.mod_ratio) / self.sample_rate

        # Generate sample indices
        t = np.arange(num_samples)

        # Calculate phase arrays
        carrier_phases = self.carrier_phase + carrier_phase_inc * t
        mod_phases = self.mod_phase + mod_phase_inc * t

        # Op2 modulation (vectorized)
        op2_mod = np.zeros(num_samples)
        if self.op2_enabled and self.op2_amount > 0.001:
            op2_phase_inc = 2 * np.pi * (self.carrier_freq * self.op2_ratio) / self.sample_rate
            op2_phases = self.op2_phase + op2_phase_inc * t
            op2_mod = np.sin(op2_phases) * self.op2_amount * self.mod_index
            self.op2_phase = (self.op2_phase + op2_phase_inc * num_samples) % (2 * np.pi)

        # Modulator with feedback and op2
        # For feedback, use previous frame's final mod value as approximation
        feedback_term = self.feedback * np.sin(mod_phases)
        mod_signal = self._generate_waveform_vectorized(
            mod_phases + feedback_term + op2_mod,
            self.mod_waveform
        )

        # Carrier with FM
        output = self._generate_waveform_vectorized(
            carrier_phases + self.mod_index * mod_signal,
            self.carrier_waveform
        ) * self.amplitude

        # Update phases for next buffer
        self.carrier_phase = (self.carrier_phase + carrier_phase_inc * num_samples) % (2 * np.pi)
        self.mod_phase = (self.mod_phase + mod_phase_inc * num_samples) % (2 * np.pi)

        return output.astype(np.float32)

    def _generate_waveform_vectorized(self, phases, waveform):
        """Generate waveform samples from phase array (vectorized)."""
        if waveform == 'sine':
            return np.sin(phases)
        elif waveform == 'triangle':
            return 2.0 * np.abs(2.0 * (phases / (2 * np.pi) % 1.0) - 1.0) - 1.0
        elif waveform == 'saw':
            return 2.0 * (phases / (2 * np.pi) % 1.0) - 1.0
        elif waveform == 'square':
            return np.sign(np.sin(phases))
        return np.sin(phases)

    def set_carrier_freq(self, freq):
        """Set carrier frequency manually."""
        self.auto_carrier_freq = False
        self.carrier_freq = freq
        self.target_carrier_freq = freq

    def set_auto_carrier_freq(self, enabled):
        """Enable/disable automatic carrier frequency from FFT."""
        self.auto_carrier_freq = bool(enabled)

    def set_mod_ratio(self, ratio):
        """Set modulator ratio."""
        self._target_mod_ratio = ratio

    def set_max_mod_index(self, index):
        """Set maximum modulation index."""
        self._target_max_mod_index = index

    def set_feedback(self, amount):
        """Set feedback amount (0-1)."""
        self._target_feedback = np.clip(amount, 0, 1)

    def set_chaos_response(self, value):
        """Set chaos response speed (0 = sluggish, 1 = twitchy)."""
        # Map 0-1 to 0.01-0.5
        self.chaos_smoothing = 0.01 + value * 0.49

    def set_mod_waveform(self, waveform):
        """Set modulator waveform: 'sine', 'triangle', 'saw', 'square'."""
        if waveform in ('sine', 'triangle', 'saw', 'square'):
            self.mod_waveform = waveform

    def set_carrier_waveform(self, waveform):
        """Set carrier waveform: 'sine', 'triangle', 'saw', 'square'."""
        if waveform in ('sine', 'triangle', 'saw', 'square'):
            self.carrier_waveform = waveform

    def set_op2_enabled(self, enabled):
        """Enable/disable second operator."""
        self.op2_enabled = bool(enabled)

    def set_op2_ratio(self, ratio):
        """Set second operator ratio."""
        self._target_op2_ratio = np.clip(ratio, 0.5, 16.0)

    def set_op2_amount(self, amount):
        """Set second operator modulation amount (0-1)."""
        self._target_op2_amount = np.clip(amount, 0.0, 1.0)

    def set_portamento(self, value):
        """Set portamento/glide time (0 = instant, 1 = slow)."""
        self.portamento = np.clip(value, 0.0, 1.0)

    def sync_to_fundamental(self, freq, octave_offset=0):
        """
        Sync carrier to a global fundamental frequency.
        Disables auto-carrier and sets fixed carrier pitch.

        Args:
            freq: Base fundamental frequency in Hz
            octave_offset: Octave shift (-2 to +2)
        """
        synced_freq = freq * (2.0 ** octave_offset)
        synced_freq = np.clip(synced_freq, 20, 2000)
        self.auto_carrier_freq = False
        self.target_carrier_freq = synced_freq

    def unsync(self):
        """
        Unsync from global fundamental.
        Carrier frequency remains at current value (no auto-frequency).
        """
        pass  # Keep current carrier frequency

    def reset(self):
        """Reset synth state."""
        self.carrier_phase = 0.0
        self.mod_phase = 0.0
        self.op2_phase = 0.0
        self.mod_index = 0.0
        self.target_mod_index = 0.0
        self.carrier_freq = 220.0
        self.target_carrier_freq = 220.0
        self.mod_ratio = 2.0
        self._target_mod_ratio = 2.0
        self.feedback = 0.0
        self._target_feedback = 0.0
        self.max_mod_index = 10.0
        self._target_max_mod_index = 10.0
        self.op2_ratio = 3.0
        self._target_op2_ratio = 3.0
        self.op2_amount = 0.5
        self._target_op2_amount = 0.5
