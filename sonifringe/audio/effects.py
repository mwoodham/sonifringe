"""
Global Audio Effects
Chorus, Delay, and Reverb for adding depth and space.
"""

import numpy as np


class Chorus:
    """
    Simple stereo chorus effect using modulated delay lines.
    Adds width and subtle movement.
    """

    def __init__(self, sample_rate=48000):
        self.sample_rate = sample_rate
        self.enabled = True  # Enabled by default - control with mix slider

        # Delay line (max ~50ms)
        self.max_delay_samples = int(sample_rate * 0.05)
        self.buffer = np.zeros(self.max_delay_samples, dtype=np.float32)
        self.write_pos = 0

        # LFO for modulation
        self.lfo_phase = 0.0
        self.rate = 0.5  # Hz
        self._target_rate = 0.5
        self.depth = 0.3  # 0-1
        self._target_depth = 0.3

        # Mix
        self.mix = 0.3  # Wet/dry (0 = dry, 1 = wet)
        self._target_mix = 0.3

        # Base delay time (center of modulation)
        self.base_delay = 0.015  # 15ms

    def process(self, input_signal):
        """Process audio through chorus."""
        # Always smooth parameters even when bypassed, so mix can recover
        smooth = 0.1
        self.rate += (self._target_rate - self.rate) * smooth
        self.depth += (self._target_depth - self.depth) * smooth
        self.mix += (self._target_mix - self.mix) * smooth

        if not self.enabled or self.mix < 0.01:
            return input_signal

        num_samples = len(input_signal)
        output = np.zeros(num_samples, dtype=np.float32)

        # LFO
        lfo_inc = 2 * np.pi * self.rate / self.sample_rate
        t = np.arange(num_samples)
        lfo = np.sin(self.lfo_phase + lfo_inc * t)
        self.lfo_phase = (self.lfo_phase + lfo_inc * num_samples) % (2 * np.pi)

        # Modulated delay time in samples
        delay_mod = self.depth * 0.01 * self.sample_rate  # Max 10ms modulation
        base_delay_samples = self.base_delay * self.sample_rate
        delay_samples = base_delay_samples + lfo * delay_mod

        # Write input to buffer and read with modulated delay
        for i in range(num_samples):
            # Write to buffer
            self.buffer[self.write_pos] = input_signal[i]

            # Read with interpolated delay
            delay = delay_samples[i]
            read_pos = self.write_pos - delay
            if read_pos < 0:
                read_pos += self.max_delay_samples

            # Linear interpolation
            idx0 = int(read_pos) % self.max_delay_samples
            idx1 = (idx0 + 1) % self.max_delay_samples
            frac = read_pos - int(read_pos)
            delayed = self.buffer[idx0] * (1 - frac) + self.buffer[idx1] * frac

            output[i] = delayed
            self.write_pos = (self.write_pos + 1) % self.max_delay_samples

        # Mix wet/dry
        return input_signal * (1 - self.mix) + output * self.mix

    def set_rate(self, rate):
        """Set LFO rate in Hz (0.1 - 5.0)."""
        self._target_rate = np.clip(rate, 0.1, 5.0)

    def set_depth(self, depth):
        """Set modulation depth (0-1)."""
        self._target_depth = np.clip(depth, 0.0, 1.0)

    def set_mix(self, mix):
        """Set wet/dry mix (0 = dry, 1 = wet)."""
        self._target_mix = np.clip(mix, 0.0, 1.0)

    def set_enabled(self, enabled):
        """Enable/disable chorus."""
        self.enabled = bool(enabled)

    def reset(self):
        """Reset chorus state."""
        self.buffer = np.zeros(self.max_delay_samples, dtype=np.float32)
        self.write_pos = 0
        self.lfo_phase = 0.0


class Delay:
    """
    Simple delay effect with feedback.
    Adds rhythmic depth and space.
    """

    def __init__(self, sample_rate=48000):
        self.sample_rate = sample_rate
        self.enabled = True  # Enabled by default - control with mix slider

        # Delay line (max 2 seconds)
        self.max_delay_samples = int(sample_rate * 2.0)
        self.buffer = np.zeros(self.max_delay_samples, dtype=np.float32)
        self.write_pos = 0

        # Parameters
        self.time = 0.3  # Delay time in seconds
        self._target_time = 0.3
        self.feedback = 0.4  # 0-1 (be careful above 0.9)
        self._target_feedback = 0.4
        self.mix = 0.3  # Wet/dry
        self._target_mix = 0.3

        # High-cut filter on feedback (darkens repeats)
        self.damping = 0.3  # 0 = bright, 1 = dark
        self._filter_state = 0.0

    def process(self, input_signal):
        """Process audio through delay."""
        # Always smooth parameters even when bypassed, so mix can recover
        smooth = 0.1
        self.time += (self._target_time - self.time) * smooth
        self.feedback += (self._target_feedback - self.feedback) * smooth
        self.mix += (self._target_mix - self.mix) * smooth

        if not self.enabled or self.mix < 0.01:
            return input_signal

        num_samples = len(input_signal)
        output = np.zeros(num_samples, dtype=np.float32)

        delay_samples = int(self.time * self.sample_rate)
        delay_samples = min(delay_samples, self.max_delay_samples - 1)

        # Filter coefficient for damping
        damp_coef = self.damping * 0.7

        for i in range(num_samples):
            # Read from delay line
            read_pos = (self.write_pos - delay_samples) % self.max_delay_samples
            delayed = self.buffer[read_pos]

            # Apply damping filter to feedback
            self._filter_state = delayed * (1 - damp_coef) + self._filter_state * damp_coef
            filtered_delayed = self._filter_state

            # Write input + filtered feedback to buffer
            self.buffer[self.write_pos] = input_signal[i] + filtered_delayed * self.feedback

            output[i] = delayed
            self.write_pos = (self.write_pos + 1) % self.max_delay_samples

        # Soft clip output to prevent harsh clipping from feedback
        output = np.tanh(output)

        # Mix wet/dry
        return input_signal * (1 - self.mix) + output * self.mix

    def set_time(self, time):
        """Set delay time in seconds (0.01 - 2.0)."""
        self._target_time = np.clip(time, 0.01, 2.0)

    def set_feedback(self, feedback):
        """Set feedback amount (0-0.95)."""
        self._target_feedback = np.clip(feedback, 0.0, 0.95)

    def set_mix(self, mix):
        """Set wet/dry mix (0 = dry, 1 = wet)."""
        self._target_mix = np.clip(mix, 0.0, 1.0)

    def set_damping(self, damping):
        """Set high-frequency damping (0 = bright, 1 = dark)."""
        self.damping = np.clip(damping, 0.0, 1.0)

    def set_enabled(self, enabled):
        """Enable/disable delay."""
        self.enabled = bool(enabled)

    def reset(self):
        """Reset delay state."""
        self.buffer = np.zeros(self.max_delay_samples, dtype=np.float32)
        self.write_pos = 0
        self._filter_state = 0.0


class Reverb:
    """
    Simple Schroeder-style reverb.
    Adds space and atmosphere.
    """

    def __init__(self, sample_rate=48000):
        self.sample_rate = sample_rate
        self.enabled = True  # Enabled by default - control with mix slider

        # Comb filter delay times (in samples) - prime-ish numbers for less coloration
        self.comb_delays = [
            int(sample_rate * 0.0297),
            int(sample_rate * 0.0371),
            int(sample_rate * 0.0411),
            int(sample_rate * 0.0437),
        ]

        # Allpass filter delay times
        self.allpass_delays = [
            int(sample_rate * 0.0050),
            int(sample_rate * 0.0017),
        ]

        # Comb filter buffers and state
        self.comb_buffers = [np.zeros(d + 1, dtype=np.float32) for d in self.comb_delays]
        self.comb_positions = [0] * len(self.comb_delays)
        self.comb_filter_states = [0.0] * len(self.comb_delays)

        # Allpass filter buffers and state
        self.allpass_buffers = [np.zeros(d + 1, dtype=np.float32) for d in self.allpass_delays]
        self.allpass_positions = [0] * len(self.allpass_delays)

        # Parameters
        self.decay = 0.5  # Room size (0-1)
        self._target_decay = 0.5
        self.damping = 0.3  # High-frequency absorption
        self.mix = 0.2  # Wet/dry
        self._target_mix = 0.2

        # Input gain for reverb level
        self._input_gain = 0.8

    def process(self, input_signal):
        """Process audio through reverb."""
        # Always smooth parameters even when bypassed, so mix can recover
        smooth = 0.1
        self.decay += (self._target_decay - self.decay) * smooth
        self.mix += (self._target_mix - self.mix) * smooth

        if not self.enabled or self.mix < 0.01:
            return input_signal

        num_samples = len(input_signal)
        output = np.zeros(num_samples, dtype=np.float32)

        # Feedback coefficient from decay
        # Reduced range to prevent runaway gain and clipping
        feedback = 0.5 + self.decay * 0.35  # 0.5 to 0.85

        # Damping coefficient
        damp = self.damping * 0.5

        # Apply input gain to prevent overloading
        input_scaled = input_signal * self._input_gain

        for i in range(num_samples):
            inp = input_scaled[i]

            # Parallel comb filters
            comb_sum = 0.0
            for c in range(len(self.comb_delays)):
                buf = self.comb_buffers[c]
                pos = self.comb_positions[c]
                delay = self.comb_delays[c]

                # Read from comb
                read_pos = (pos - delay) % len(buf)
                delayed = buf[read_pos]

                # Apply damping (one-pole lowpass on feedback)
                self.comb_filter_states[c] = delayed * (1 - damp) + self.comb_filter_states[c] * damp
                filtered = self.comb_filter_states[c]

                # Write input + feedback
                buf[pos] = inp + filtered * feedback

                comb_sum += delayed
                self.comb_positions[c] = (pos + 1) % len(buf)

            # Average comb outputs
            reverb_signal = comb_sum / len(self.comb_delays)

            # Series allpass filters
            for a in range(len(self.allpass_delays)):
                buf = self.allpass_buffers[a]
                pos = self.allpass_positions[a]
                delay = self.allpass_delays[a]

                read_pos = (pos - delay) % len(buf)
                delayed = buf[read_pos]

                # Allpass formula
                allpass_coef = 0.5
                buf[pos] = reverb_signal + delayed * allpass_coef
                reverb_signal = delayed - reverb_signal * allpass_coef

                self.allpass_positions[a] = (pos + 1) % len(buf)

            output[i] = reverb_signal

        # Soft clip wet signal to prevent harsh clipping
        output = np.tanh(output)

        # Wet/dry crossfade (bounded to +/-1, matching delay/chorus). The previous
        # send-style mix (dry + wet*mix) could reach +/-2 at high mix and slam the
        # master limiter into harsh distortion.
        return input_signal * (1 - self.mix) + output * self.mix

    def set_decay(self, decay):
        """Set reverb decay/room size (0-1)."""
        self._target_decay = np.clip(decay, 0.0, 1.0)

    def set_damping(self, damping):
        """Set high-frequency damping (0 = bright, 1 = dark)."""
        self.damping = np.clip(damping, 0.0, 1.0)

    def set_mix(self, mix):
        """Set wet/dry mix (0 = dry, 1 = wet)."""
        self._target_mix = np.clip(mix, 0.0, 1.0)

    def set_enabled(self, enabled):
        """Enable/disable reverb."""
        self.enabled = bool(enabled)

    def reset(self):
        """Reset reverb state."""
        for buf in self.comb_buffers:
            buf.fill(0)
        for buf in self.allpass_buffers:
            buf.fill(0)
        self.comb_positions = [0] * len(self.comb_delays)
        self.allpass_positions = [0] * len(self.allpass_delays)
        self.comb_filter_states = [0.0] * len(self.comb_delays)


class EffectsChain:
    """
    Master effects chain combining chorus, delay, and reverb.
    """

    def __init__(self, sample_rate=48000):
        self.sample_rate = sample_rate
        self.chorus = Chorus(sample_rate)
        self.delay = Delay(sample_rate)
        self.reverb = Reverb(sample_rate)

    def process(self, input_signal):
        """Process audio through the full effects chain."""
        signal = input_signal

        # Order: Chorus -> Delay -> Reverb
        # Each effect is wrapped individually so one failing doesn't kill the others
        for effect in (self.chorus, self.delay, self.reverb):
            try:
                signal = effect.process(signal)
                # Guard against NaN/Inf propagation which can corrupt downstream effects
                if not np.isfinite(signal).all():
                    signal = np.nan_to_num(signal, nan=0.0, posinf=0.0, neginf=0.0)
                    effect.reset()
            except Exception:
                # Effect crashed - reset it and pass signal through unaffected
                try:
                    effect.reset()
                except Exception:
                    pass

        return signal

    def reset(self):
        """Reset all effects."""
        self.chorus.reset()
        self.delay.reset()
        self.reverb.reset()
