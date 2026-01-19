"""
Audio Mixer
4-channel mixer for blending sonification algorithms.
"""

import numpy as np
from .additive import AdditiveSynth
from .waveform import WaveformSynth
from .fm import FMSynth
from .motion import MotionSynth


class Mixer:
    """
    4-channel mixer for blending different sonification approaches.
    Includes per-channel controls and master output processing.
    """

    def __init__(self, sample_rate=48000):
        self.sample_rate = sample_rate

        # Initialize synths
        self.synths = {
            'additive': AdditiveSynth(sample_rate=sample_rate),
            'waveform': WaveformSynth(sample_rate=sample_rate),
            'fm': FMSynth(sample_rate=sample_rate),
            'motion': MotionSynth(sample_rate=sample_rate)
        }

        # Channel levels (0-1)
        self.levels = {
            'additive': 0.7,
            'waveform': 0.0,
            'fm': 0.3,
            'motion': 0.2
        }

        # Channel mutes
        self.mutes = {
            'additive': False,
            'waveform': False,
            'fm': False,
            'motion': False
        }

        # Channel solos (if any solo is active, only solo'd channels play)
        self.solos = {
            'additive': False,
            'waveform': False,
            'fm': False,
            'motion': False
        }

        # Per-channel pan (-1 to 1) - for future stereo
        self.pans = {
            'additive': 0.0,
            'waveform': 0.0,
            'fm': 0.0,
            'motion': 0.0
        }

        # Motion modulation routing
        self.motion_modulates_additive = True
        self.motion_modulates_fm = True
        self.motion_mod_amount = 0.3

        # Output metering
        self.channel_peaks = {name: 0.0 for name in self.synths}
        self.master_peak = 0.0

    def update(self, data):
        """Update all synths with new analysis data."""
        fft_data = data.get('fft')
        line_data = data.get('line')
        motion_value = data.get('motion', 0.0)

        # Update each synth
        self.synths['additive'].update(fft_data)
        self.synths['waveform'].update(line_data, fft_data)
        self.synths['fm'].update(fft_data, line_data)
        self.synths['motion'].update(line_data, motion_value)

    def process(self, data, num_samples, sample_rate):
        """Process all channels and return mixed output."""
        # Update synths with latest data
        self.update(data)

        # Check if any solo is active
        any_solo = any(self.solos.values())

        # Generate audio from each channel
        outputs = {}
        for name, synth in self.synths.items():
            # Skip if muted or (solo active and not solo'd)
            if self.mutes[name]:
                outputs[name] = np.zeros(num_samples, dtype=np.float32)
                continue
            if any_solo and not self.solos[name]:
                outputs[name] = np.zeros(num_samples, dtype=np.float32)
                continue

            # Generate audio
            outputs[name] = synth.generate(num_samples)

            # Apply level
            outputs[name] *= self.levels[name]

            # Update peak meter
            peak = np.abs(outputs[name]).max()
            self.channel_peaks[name] = max(self.channel_peaks[name] * 0.95, peak)

        # Get motion modulation
        motion_mod = self.synths['motion'].get_modulation()

        # Apply motion modulation to other channels
        if self.motion_modulates_additive:
            mod_factor = 1.0 - (1.0 - motion_mod) * self.motion_mod_amount
            outputs['additive'] *= mod_factor

        if self.motion_modulates_fm:
            mod_factor = 1.0 - (1.0 - motion_mod) * self.motion_mod_amount
            outputs['fm'] *= mod_factor

        # Mix all channels
        mixed = np.zeros(num_samples, dtype=np.float32)
        for output in outputs.values():
            mixed += output

        # Normalize to prevent clipping
        num_active = sum(1 for name in self.synths
                        if self.levels[name] > 0 and not self.mutes[name]
                        and (not any_solo or self.solos[name]))
        if num_active > 1:
            mixed /= np.sqrt(num_active)

        # Update master peak
        self.master_peak = max(self.master_peak * 0.95, np.abs(mixed).max())

        return mixed

    def set_level(self, channel, level):
        """Set channel level (0-1)."""
        if channel in self.levels:
            self.levels[channel] = np.clip(level, 0.0, 1.0)

    def set_mute(self, channel, muted):
        """Set channel mute state."""
        if channel in self.mutes:
            self.mutes[channel] = muted

    def set_solo(self, channel, solo):
        """Set channel solo state."""
        if channel in self.solos:
            self.solos[channel] = solo

    def get_channel_peak(self, channel):
        """Get peak level for a channel."""
        return self.channel_peaks.get(channel, 0.0)

    def get_master_peak(self):
        """Get master output peak level."""
        return self.master_peak

    def get_synth(self, name):
        """Get a synth instance for parameter access."""
        return self.synths.get(name)

    def reset_all(self):
        """Reset all synths."""
        for synth in self.synths.values():
            synth.reset()

    def set_motion_modulation(self, target, enabled):
        """Enable/disable motion modulation routing."""
        if target == 'additive':
            self.motion_modulates_additive = enabled
        elif target == 'fm':
            self.motion_modulates_fm = enabled

    def set_motion_mod_amount(self, amount):
        """Set motion modulation amount (0-1)."""
        self.motion_mod_amount = np.clip(amount, 0.0, 1.0)
