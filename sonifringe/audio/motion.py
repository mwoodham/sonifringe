"""
Motion Detection Synthesis
Frame-to-frame changes create rhythm and tremolo.
Feel the mirror movements as sound.
"""

import numpy as np


class MotionSynth:
    """
    Synthesizer that responds to motion/changes in the interference pattern.
    Creates rhythmic and tremolo effects from mirror adjustments.
    """

    def __init__(self, sample_rate=48000):
        self.sample_rate = sample_rate

        # Motion tracking
        self.prev_line = None
        self.motion_amount = 0.0
        self.motion_smoothing = 0.3

        # Pulse generator
        self.pulse_phase = 0.0
        self.pulse_freq = 2.0  # Hz (LFO/tremolo rate)
        self.pulse_decay = 0.95

        # Tremolo LFO
        self.tremolo_phase = 0.0
        self.tremolo_depth = 0.0
        self.target_tremolo_depth = 0.0

        # Pulse sound
        self.pulse_freq_audio = 880.0  # Pitch in Hz
        self._target_pulse_freq_audio = 880.0
        self.pulse_env = 0.0
        self.pulse_osc_phase = 0.0

        # NEW: Waveform type for pulse: 'sine', 'square', 'saw', 'triangle'
        self.waveform = 'sine'

        # NEW: Noise type: 'white', 'pink', 'brown'
        self.noise_type = 'white'
        self._pink_state = np.zeros(7)  # For pink noise generator
        self._brown_state = 0.0  # For brown noise generator

        # NEW: Attack time (how fast envelope rises)
        self.attack = 0.5  # 0.0 = instant, 1.0 = slow

        # Mode: 'tremolo', 'pulse', 'both'
        self.mode = 'both'

        # Threshold for triggering pulses (lower = more sensitive)
        self.motion_threshold = 0.02

        # Output intensity/volume (reduced to prevent clipping)
        self.intensity = 0.5
        self._target_intensity = 0.5

        # Parameter smoothing rate
        self._param_smoothing = 0.02

        # NEW: Brightness/filter control
        self.brightness = 1.0  # 0.0 = dark/muffled, 1.0 = bright/full
        self._target_brightness = 1.0
        self._filter_state = 0.0

        # Output for modulating other synths
        self.modulation_output = 0.0

    def update(self, line_data=None, motion_value=None):
        """Update motion detection from line data or direct motion value."""
        if motion_value is not None:
            # Direct motion value provided
            self.motion_amount = motion_value
        elif line_data is not None:
            # Calculate motion from line difference
            line = line_data.astype(float)

            if self.prev_line is not None and len(line) == len(self.prev_line):
                # Calculate difference
                diff = np.abs(line - self.prev_line)
                motion = np.mean(diff) / 255.0  # Normalize

                # Cross-correlation for shift detection
                correlation = np.correlate(line, self.prev_line, mode='same')
                peak_offset = np.argmax(correlation) - len(correlation) // 2
                shift_motion = abs(peak_offset) / len(line)

                # Combine metrics
                self.motion_amount = motion * 0.5 + shift_motion * 0.5

            self.prev_line = line.copy()

        # Trigger pulse on sudden motion (with attack control)
        if self.motion_amount > self.motion_threshold:
            attack_rate = 1.0 - (self.attack * 0.95)  # 0.05 to 1.0
            self.pulse_env = min(1.0, self.pulse_env + self.motion_amount * attack_rate)

        # Map motion to tremolo depth
        self.target_tremolo_depth = np.clip(self.motion_amount * 3, 0, 1)

    def _generate_waveform(self, phase):
        """Generate sample based on waveform type."""
        if self.waveform == 'sine':
            return np.sin(phase)
        elif self.waveform == 'square':
            return 1.0 if np.sin(phase) > 0 else -1.0
        elif self.waveform == 'saw':
            return 2.0 * (phase / (2 * np.pi)) - 1.0
        elif self.waveform == 'triangle':
            return 2.0 * abs(2.0 * (phase / (2 * np.pi)) - 1.0) - 1.0
        return np.sin(phase)

    def _generate_noise(self):
        """Generate noise sample based on noise type."""
        if self.noise_type == 'white':
            return np.random.uniform(-1.0, 1.0)
        elif self.noise_type == 'pink':
            # Voss-McCartney algorithm for pink noise
            white = np.random.uniform(-1.0, 1.0)
            self._pink_state[0] = 0.99886 * self._pink_state[0] + white * 0.0555179
            self._pink_state[1] = 0.99332 * self._pink_state[1] + white * 0.0750759
            self._pink_state[2] = 0.96900 * self._pink_state[2] + white * 0.1538520
            self._pink_state[3] = 0.86650 * self._pink_state[3] + white * 0.3104856
            self._pink_state[4] = 0.55000 * self._pink_state[4] + white * 0.5329522
            self._pink_state[5] = -0.7616 * self._pink_state[5] - white * 0.0168980
            pink = (sum(self._pink_state[:6]) + white * 0.5362) * 0.11
            self._pink_state[6] = white * 0.115926
            return np.clip(pink, -1.0, 1.0)
        elif self.noise_type == 'brown':
            # Brown noise (integrated white noise)
            white = np.random.uniform(-1.0, 1.0)
            self._brown_state = (self._brown_state + (0.02 * white)) / 1.02
            return np.clip(self._brown_state * 3.5, -1.0, 1.0)
        return np.random.uniform(-1.0, 1.0)

    def generate(self, num_samples):
        """Generate motion-reactive audio (vectorized)."""
        output = np.zeros(num_samples, dtype=np.float32)

        # Smooth parameters per-buffer
        smooth = 0.1
        self.pulse_freq_audio += (self._target_pulse_freq_audio - self.pulse_freq_audio) * smooth
        self.intensity += (self._target_intensity - self.intensity) * smooth
        self.tremolo_depth += (self.target_tremolo_depth - self.tremolo_depth) * smooth
        self.brightness += (self._target_brightness - self.brightness) * smooth

        # Phase increments
        tremolo_inc = 2 * np.pi * self.pulse_freq / self.sample_rate
        pulse_osc_inc = 2 * np.pi * self.pulse_freq_audio / self.sample_rate

        # Generate time array
        t = np.arange(num_samples)

        # Tremolo LFO (vectorized)
        tremolo_phases = self.tremolo_phase + tremolo_inc * t
        tremolo_lfo = 0.5 + 0.5 * np.sin(tremolo_phases)
        self.tremolo_phase = (self.tremolo_phase + tremolo_inc * num_samples) % (2 * np.pi)

        # Store final modulation output for other synths
        self.modulation_output = 1.0 - (self.tremolo_depth * (1.0 - tremolo_lfo[-1]))

        # Pulse sound (triggered by motion) - vectorized
        if self.mode in ('pulse', 'both') and self.pulse_env > 0.01:
            # Generate pulse oscillator phases
            pulse_phases = self.pulse_osc_phase + pulse_osc_inc * t

            # Generate waveform (vectorized)
            if self.waveform == 'sine':
                pulse_wave = np.sin(pulse_phases)
            elif self.waveform == 'square':
                pulse_wave = np.sign(np.sin(pulse_phases))
            elif self.waveform == 'saw':
                pulse_wave = 2.0 * (pulse_phases / (2 * np.pi) % 1.0) - 1.0
            elif self.waveform == 'triangle':
                pulse_wave = 2.0 * np.abs(2.0 * (pulse_phases / (2 * np.pi) % 1.0) - 1.0) - 1.0
            else:
                pulse_wave = np.sin(pulse_phases)

            # Apply decaying envelope (vectorized)
            decay_factors = self.pulse_decay ** t
            envelope = self.pulse_env * decay_factors
            output += pulse_wave * envelope

            # Update state for next buffer
            self.pulse_osc_phase = (self.pulse_osc_phase + pulse_osc_inc * num_samples) % (2 * np.pi)
            self.pulse_env *= self.pulse_decay ** num_samples

        # Noise burst on motion (vectorized)
        if self.mode in ('tremolo', 'both') and self.motion_amount > self.motion_threshold:
            noise_level = min(1.0, self.motion_amount * 5)
            if self.noise_type == 'white':
                noise = np.random.uniform(-1.0, 1.0, num_samples)
            elif self.noise_type == 'pink':
                # Approximate pink noise using filtered white noise
                white = np.random.uniform(-1.0, 1.0, num_samples)
                # Simple pink approximation: lowpass filter
                from scipy.signal import lfilter
                b = [0.049922035, -0.095993537, 0.050612699, -0.004408786]
                a = [1, -2.494956002, 2.017265875, -0.522189400]
                noise = lfilter(b, a, white) * 0.5
            elif self.noise_type == 'brown':
                # Brown noise: integrated white noise
                white = np.random.uniform(-0.1, 0.1, num_samples)
                noise = np.cumsum(white)
                noise = noise - np.mean(noise)  # Remove DC
                noise = noise / (np.max(np.abs(noise)) + 1e-10)  # Normalize
            else:
                noise = np.random.uniform(-1.0, 1.0, num_samples)
            output += noise * 0.3 * noise_level

        # Apply intensity multiplier
        output *= self.intensity

        # Apply brightness filter (low-pass)
        if self.brightness < 1.0:
            cutoff = 200 + self.brightness * 10000
            alpha = np.exp(-2 * np.pi * cutoff / self.sample_rate)
            from scipy.signal import lfilter
            b = [1 - alpha]
            a = [1, -alpha]
            output, zf = lfilter(b, a, output, zi=[self._filter_state])
            self._filter_state = zf[0]

        return output.astype(np.float32)

    def get_modulation(self):
        """Get current modulation value for affecting other synths."""
        return self.modulation_output

    def set_mode(self, mode):
        """Set operation mode: 'tremolo', 'pulse', or 'both'."""
        self.mode = mode

    def set_pulse_freq(self, freq):
        """Set pulse/tremolo LFO frequency (Hz)."""
        self.pulse_freq = freq

    def set_pitch(self, freq):
        """Set pulse tone pitch (Hz)."""
        self._target_pulse_freq_audio = np.clip(freq, 20, 2000)

    def set_waveform(self, waveform):
        """Set pulse waveform: 'sine', 'square', 'saw', 'triangle'."""
        if waveform in ('sine', 'square', 'saw', 'triangle'):
            self.waveform = waveform

    def set_noise_type(self, noise_type):
        """Set noise type: 'white', 'pink', 'brown'."""
        if noise_type in ('white', 'pink', 'brown'):
            self.noise_type = noise_type

    def set_decay(self, decay):
        """Set envelope decay rate (0.0 = fast, 1.0 = slow)."""
        # Map 0-1 to 0.9-0.999
        self.pulse_decay = 0.9 + decay * 0.099

    def set_attack(self, attack):
        """Set envelope attack rate (0.0 = instant, 1.0 = slow)."""
        self.attack = np.clip(attack, 0.0, 1.0)

    def set_threshold(self, threshold):
        """Set motion detection threshold."""
        self.motion_threshold = threshold

    def set_intensity(self, intensity):
        """Set output intensity/volume (0-5 for boosting)."""
        self._target_intensity = intensity

    def set_brightness(self, value):
        """Set brightness/filter (0.0 = dark, 1.0 = bright)."""
        self._target_brightness = np.clip(value, 0.0, 1.0)

    def sync_to_fundamental(self, freq, octave_offset=0):
        """
        Sync pulse pitch to a global fundamental frequency.

        Args:
            freq: Base fundamental frequency in Hz
            octave_offset: Octave shift (-2 to +2)
        """
        synced_freq = freq * (2.0 ** octave_offset)
        synced_freq = max(20, min(2000, synced_freq))
        self._target_pulse_freq_audio = synced_freq

    def unsync(self):
        """
        Unsync from global fundamental.
        Motion synth doesn't have auto-pitch, so this is a no-op.
        """
        pass

    def reset(self):
        """Reset synth state."""
        self.prev_line = None
        self.motion_amount = 0.0
        self.pulse_env = 0.0
        self.pulse_osc_phase = 0.0
        self.tremolo_phase = 0.0
        self.tremolo_depth = 0.0
        self.modulation_output = 1.0
        self._pink_state = np.zeros(7)
        self._brown_state = 0.0
        self.pulse_freq_audio = 880.0
        self._target_pulse_freq_audio = 880.0
        self.intensity = 0.5
        self._target_intensity = 0.5
        self.brightness = 1.0
        self._target_brightness = 1.0
        self._filter_state = 0.0
