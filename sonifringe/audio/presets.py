"""
Audio Preset Manager
Handles saving, loading, and interpolating between audio presets.
"""

import json
import os
from pathlib import Path
from typing import Dict, Any, Optional
import numpy as np


class PresetManager:
    """
    Manages 8 user-saveable audio presets with interpolation support.
    Presets persist to JSON file.
    """

    NUM_PRESETS = 8
    PRESET_FILE = "audio_presets.json"

    def __init__(self, app_dir: Optional[str] = None):
        # Determine storage location
        if app_dir:
            self.storage_dir = Path(app_dir)
        else:
            self.storage_dir = Path.home() / ".sonifringe"

        self.storage_dir.mkdir(parents=True, exist_ok=True)
        self.preset_path = self.storage_dir / self.PRESET_FILE

        # Initialize empty presets
        self.presets: Dict[int, Optional[Dict[str, Any]]] = {
            i: None for i in range(self.NUM_PRESETS)
        }

        # Interpolation state
        self._interpolating = False
        self._interp_start_state: Optional[Dict] = None
        self._interp_target_state: Optional[Dict] = None
        self._interp_effects_chain = None
        self._interp_progress = 0.0
        self._last_applied_state: Optional[Dict] = None  # For UI sync during interpolation
        self.transition_time = 1.0  # seconds

        # Load existing presets
        self._load_presets()

    def _load_presets(self):
        """Load presets from disk."""
        if self.preset_path.exists():
            try:
                with open(self.preset_path, 'r') as f:
                    data = json.load(f)
                    for key, value in data.items():
                        idx = int(key)
                        if 0 <= idx < self.NUM_PRESETS:
                            self.presets[idx] = value
            except (json.JSONDecodeError, IOError) as e:
                print(f"Warning: Could not load presets: {e}")

    def _convert_to_native(self, obj):
        """Convert numpy types to native Python types for JSON serialization."""
        if isinstance(obj, dict):
            return {k: self._convert_to_native(v) for k, v in obj.items()}
        elif isinstance(obj, (list, tuple)):
            return [self._convert_to_native(v) for v in obj]
        elif isinstance(obj, (np.integer,)):
            return int(obj)
        elif isinstance(obj, (np.floating,)):
            return float(obj)
        elif isinstance(obj, np.ndarray):
            return obj.tolist()
        return obj

    def _save_presets(self):
        """Save presets to disk."""
        try:
            # Convert to JSON-serializable format (handle numpy types)
            data = {str(k): self._convert_to_native(v)
                    for k, v in self.presets.items() if v is not None}
            with open(self.preset_path, 'w') as f:
                json.dump(data, f, indent=2)
        except IOError as e:
            print(f"Warning: Could not save presets: {e}")

    def capture_state(self, mixer, effects_chain=None, tuning_state=None) -> Dict[str, Any]:
        """Capture current audio state from mixer, effects, and tuning."""
        state = {
            'mixer': {
                'levels': dict(mixer.levels),
                'mutes': dict(mixer.mutes),
                'solos': dict(mixer.solos),
                'motion_mod_amount': mixer.motion_mod_amount,
                'motion_modulates_additive': mixer.motion_modulates_additive,
                'motion_modulates_fm': mixer.motion_modulates_fm,
            },
            'additive': self._capture_additive(mixer.synths['additive']),
            'waveform': self._capture_waveform(mixer.synths['waveform']),
            'fm': self._capture_fm(mixer.synths['fm']),
            'motion': self._capture_motion(mixer.synths['motion']),
        }
        if effects_chain:
            state['effects'] = self._capture_effects(effects_chain)
        if tuning_state:
            state['tuning'] = tuning_state
        return state

    def _capture_additive(self, synth) -> Dict:
        return {
            # Save target values, not current (which may be mid-interpolation)
            'min_freq': synth._target_min_freq,
            'max_freq': synth._target_max_freq,
            'harmonic_mode': synth.harmonic_mode,
            'fundamental': synth.fundamental,
            'brightness': synth._target_brightness,
            'spread': synth._target_spread,
            'waveform': synth.waveform,
            'tilt': synth._target_tilt,
            'smoothing': synth.smoothing,
            # Sub-oscillator
            'sub_level': synth._target_sub_level,
            'sub_octave': synth.sub_octave,
            # Intuitive mapping modes
            'pitch_follows_spacing': synth.pitch_follows_spacing,
            'contrast_to_brightness': synth.contrast_to_brightness,
            'spacing_to_brightness': synth.spacing_to_brightness,
            # Pitch range for spacing mode
            'pitch_min': synth._pitch_min,
            'pitch_max': synth._pitch_max,
        }

    def _capture_waveform(self, synth) -> Dict:
        return {
            # Save target values, not current (which may be mid-interpolation)
            'frequency': synth.target_frequency,
            'auto_frequency': synth.auto_frequency,
            'octave': synth.octave,
            'detune': synth.detune,
            'brightness': synth._target_brightness,
            'smoothing': synth.smoothing,
            'harmonics': synth._target_harmonics,
            'morph_rate': synth.morph_rate,
            'portamento': synth.portamento,
            'interpolation': synth.interpolation,
            # Sub-oscillator
            'sub_level': synth._target_sub_level,
            'sub_octave': synth.sub_octave,
            # Spread/unison
            'spread': synth._target_spread,
            'num_voices': synth.num_voices,
            # Wave folding
            'fold_amount': synth._target_fold_amount,
        }

    def _capture_fm(self, synth) -> Dict:
        return {
            # Save target values, not current (which may be mid-interpolation)
            'carrier_freq': synth.target_carrier_freq,
            'carrier_waveform': synth.carrier_waveform,
            'mod_ratio': synth._target_mod_ratio,
            'max_mod_index': synth._target_max_mod_index,
            'feedback': synth._target_feedback,
            'chaos_smoothing': synth.chaos_smoothing,
            'mod_waveform': synth.mod_waveform,
            'op2_enabled': synth.op2_enabled,
            'op2_ratio': synth._target_op2_ratio,
            'op2_amount': synth._target_op2_amount,
            # Intuitive mapping
            'pitch_follows_spacing': synth.pitch_follows_spacing,
            # Fringe -> FM timbre mappings (pitch-stable)
            'peaks_to_depth': synth.peaks_to_depth,
            'peaks_to_op2': synth.peaks_to_op2,
            'spacing_to_harmonic_ratio': synth.spacing_to_harmonic_ratio,
            # Pitch range for spacing mode
            'pitch_min': synth._pitch_min,
            'pitch_max': synth._pitch_max,
        }

    def _capture_motion(self, synth) -> Dict:
        return {
            'mode': synth.mode,
            'pulse_freq': synth.pulse_freq,
            'motion_threshold': synth.motion_threshold,
            # Save target values, not current (which may be mid-interpolation)
            'intensity': synth._target_intensity,
            'waveform': synth.waveform,
            'attack': synth.attack,
            'pulse_decay': synth.pulse_decay,
            'noise_type': synth.noise_type,
            'pulse_freq_audio': synth._target_pulse_freq_audio,
            'brightness': synth._target_brightness,
        }

    def _capture_effects(self, effects_chain) -> Dict:
        return {
            'chorus': {
                'enabled': effects_chain.chorus.enabled,
                'mix': effects_chain.chorus.mix,
                'rate': effects_chain.chorus._target_rate,
                'depth': effects_chain.chorus._target_depth,
            },
            'delay': {
                'enabled': effects_chain.delay.enabled,
                'mix': effects_chain.delay.mix,
                'time': effects_chain.delay._target_time,
                'feedback': effects_chain.delay._target_feedback,
                'damping': effects_chain.delay.damping,
            },
            'reverb': {
                'enabled': effects_chain.reverb.enabled,
                'mix': effects_chain.reverb.mix,
                'decay': effects_chain.reverb.decay,
                'damping': effects_chain.reverb.damping,
            },
        }

    def _apply_effects(self, effects_chain, params: Dict):
        if 'chorus' in params:
            c = params['chorus']
            if 'enabled' in c:
                effects_chain.chorus.set_enabled(c['enabled'])
            if 'mix' in c:
                effects_chain.chorus.set_mix(c['mix'])
            if 'rate' in c:
                effects_chain.chorus.set_rate(c['rate'])
            if 'depth' in c:
                effects_chain.chorus.set_depth(c['depth'])
        if 'delay' in params:
            d = params['delay']
            if 'enabled' in d:
                effects_chain.delay.set_enabled(d['enabled'])
            if 'mix' in d:
                effects_chain.delay.set_mix(d['mix'])
            if 'time' in d:
                effects_chain.delay.set_time(d['time'])
            if 'feedback' in d:
                effects_chain.delay.set_feedback(d['feedback'])
            if 'damping' in d:
                effects_chain.delay.set_damping(d['damping'])
        if 'reverb' in params:
            r = params['reverb']
            if 'enabled' in r:
                effects_chain.reverb.set_enabled(r['enabled'])
            if 'mix' in r:
                effects_chain.reverb.set_mix(r['mix'])
            if 'decay' in r:
                effects_chain.reverb.set_decay(r['decay'])
            if 'damping' in r:
                effects_chain.reverb.set_damping(r['damping'])

    def apply_state(self, mixer, state: Dict[str, Any], effects_chain=None):
        """Apply a preset state to the mixer and effects."""
        if state is None:
            return

        # Apply mixer settings
        if 'mixer' in state:
            m = state['mixer']
            for name, level in m.get('levels', {}).items():
                mixer.set_level(name, level)
            for name, muted in m.get('mutes', {}).items():
                mixer.set_mute(name, muted)
            for name, solo in m.get('solos', {}).items():
                mixer.set_solo(name, solo)
            if 'motion_mod_amount' in m:
                mixer.motion_mod_amount = m['motion_mod_amount']
            if 'motion_modulates_additive' in m:
                mixer.motion_modulates_additive = m['motion_modulates_additive']
            if 'motion_modulates_fm' in m:
                mixer.motion_modulates_fm = m['motion_modulates_fm']

        # Apply synth settings
        if 'additive' in state:
            self._apply_additive(mixer.synths['additive'], state['additive'])
        if 'waveform' in state:
            self._apply_waveform(mixer.synths['waveform'], state['waveform'])
        if 'fm' in state:
            self._apply_fm(mixer.synths['fm'], state['fm'])
        if 'motion' in state:
            self._apply_motion(mixer.synths['motion'], state['motion'])

        # Apply effects settings
        if 'effects' in state and effects_chain:
            self._apply_effects(effects_chain, state['effects'])

    def _apply_additive(self, synth, params: Dict):
        if 'min_freq' in params and 'max_freq' in params:
            synth.set_frequency_range(params['min_freq'], params['max_freq'])
        if 'harmonic_mode' in params:
            synth.set_harmonic_mode(params['harmonic_mode'],
                                    params.get('fundamental', 110.0))
        if 'brightness' in params:
            synth.set_brightness(params['brightness'])
        if 'spread' in params:
            synth.set_spread(params['spread'])
        if 'waveform' in params:
            synth.set_waveform(params['waveform'])
        if 'tilt' in params:
            synth.set_tilt(params['tilt'])
        if 'smoothing' in params:
            synth.set_smoothing(params['smoothing'])
        # Sub-oscillator
        if 'sub_level' in params:
            synth.set_sub_level(params['sub_level'])
        if 'sub_octave' in params:
            synth.set_sub_octave(params['sub_octave'])
        # Intuitive mappings
        if 'pitch_follows_spacing' in params:
            synth.set_pitch_follows_spacing(params['pitch_follows_spacing'])
        if 'contrast_to_brightness' in params:
            synth.set_contrast_to_brightness(params['contrast_to_brightness'])
        if 'spacing_to_brightness' in params:
            synth.set_spacing_to_brightness(params['spacing_to_brightness'])
        # Pitch range
        if 'pitch_min' in params and 'pitch_max' in params:
            synth.set_pitch_range(params['pitch_min'], params['pitch_max'])

    def _apply_waveform(self, synth, params: Dict):
        if 'frequency' in params:
            synth.frequency = params['frequency']
        if 'auto_frequency' in params:
            synth.auto_frequency = params['auto_frequency']
        if 'octave' in params:
            synth.octave = params['octave']
        if 'detune' in params:
            synth.detune = params['detune']
        if 'brightness' in params:
            synth.set_brightness(params['brightness'])
        if 'smoothing' in params:
            synth.set_smoothing(params['smoothing'])
        if 'harmonics' in params:
            synth.set_harmonics(params['harmonics'])
        if 'morph_rate' in params:
            synth.set_morph_rate(params['morph_rate'])
        if 'portamento' in params:
            synth.portamento = params['portamento']
        if 'interpolation' in params:
            synth.interpolation = params['interpolation']
        # Sub-oscillator
        if 'sub_level' in params:
            synth.set_sub_level(params['sub_level'])
        if 'sub_octave' in params:
            synth.set_sub_octave(params['sub_octave'])
        # Spread/unison
        if 'spread' in params:
            synth.set_spread(params['spread'])
        if 'num_voices' in params:
            synth.set_num_voices(params['num_voices'])
        # Wave folding
        if 'fold_amount' in params:
            synth.set_fold_amount(params['fold_amount'])

    def _apply_fm(self, synth, params: Dict):
        if 'carrier_freq' in params:
            synth.target_carrier_freq = params['carrier_freq']
            synth.carrier_freq = params['carrier_freq']
        if 'carrier_waveform' in params:
            synth.set_carrier_waveform(params['carrier_waveform'])
        if 'mod_ratio' in params:
            synth.set_mod_ratio(params['mod_ratio'])
        if 'max_mod_index' in params:
            synth.set_max_mod_index(params['max_mod_index'])
        if 'feedback' in params:
            synth.set_feedback(params['feedback'])
        if 'chaos_smoothing' in params:
            synth.chaos_smoothing = params['chaos_smoothing']
        if 'mod_waveform' in params:
            synth.set_mod_waveform(params['mod_waveform'])
        if 'op2_enabled' in params:
            synth.set_op2_enabled(params['op2_enabled'])
        if 'op2_ratio' in params:
            synth.set_op2_ratio(params['op2_ratio'])
        if 'op2_amount' in params:
            synth.set_op2_amount(params['op2_amount'])
        # Intuitive mapping
        if 'pitch_follows_spacing' in params:
            synth.set_pitch_follows_spacing(params['pitch_follows_spacing'])
        # Fringe -> FM timbre mappings
        if 'peaks_to_depth' in params:
            synth.set_peaks_to_depth(params['peaks_to_depth'])
        if 'peaks_to_op2' in params:
            synth.set_peaks_to_op2(params['peaks_to_op2'])
        if 'spacing_to_harmonic_ratio' in params:
            synth.set_spacing_to_harmonic_ratio(params['spacing_to_harmonic_ratio'])
        # Pitch range
        if 'pitch_min' in params and 'pitch_max' in params:
            synth.set_pitch_range(params['pitch_min'], params['pitch_max'])

    def _apply_motion(self, synth, params: Dict):
        if 'mode' in params:
            synth.set_mode(params['mode'])
        if 'pulse_freq' in params:
            synth.pulse_freq = params['pulse_freq']
        if 'motion_threshold' in params:
            synth.set_threshold(params['motion_threshold'])
        if 'intensity' in params:
            synth.set_intensity(params['intensity'])
        if 'waveform' in params:
            synth.set_waveform(params['waveform'])
        if 'attack' in params:
            synth.set_attack(params['attack'])
        if 'pulse_decay' in params:
            synth.pulse_decay = params['pulse_decay']
        if 'noise_type' in params:
            synth.set_noise_type(params['noise_type'])
        if 'pulse_freq_audio' in params:
            synth.set_pitch(params['pulse_freq_audio'])
        if 'brightness' in params:
            synth.set_brightness(params['brightness'])

    def save_preset(self, index: int, mixer, effects_chain=None, tuning_state=None) -> bool:
        """Save current state to a preset slot."""
        if not 0 <= index < self.NUM_PRESETS:
            return False

        self.presets[index] = self.capture_state(mixer, effects_chain, tuning_state)
        self._save_presets()
        return True

    def recall_preset(self, index: int, mixer, effects_chain=None, tuning_state=None, interpolate: bool = True) -> bool:
        """Recall a preset, optionally interpolating."""
        if not 0 <= index < self.NUM_PRESETS:
            return False

        target = self.presets[index]
        if target is None:
            return False

        if interpolate and self.transition_time > 0:
            # Start interpolation
            self._interp_start_state = self.capture_state(mixer, effects_chain, tuning_state)
            self._interp_target_state = target
            self._interp_progress = 0.0
            self._interpolating = True
            self._interp_effects_chain = effects_chain
        else:
            # Instant recall
            self._last_applied_state = target
            self.apply_state(mixer, target, effects_chain)

        return True

    def update_interpolation(self, mixer, delta_time: float) -> bool:
        """Update interpolation progress. Returns True if still interpolating."""
        if not self._interpolating:
            return False

        effects_chain = getattr(self, '_interp_effects_chain', None)

        # Advance progress
        if self.transition_time > 0:
            self._interp_progress += delta_time / self.transition_time
        else:
            self._interp_progress = 1.0

        if self._interp_progress >= 1.0:
            # Interpolation complete
            self._interp_progress = 1.0
            self._last_applied_state = self._interp_target_state
            self.apply_state(mixer, self._interp_target_state, effects_chain)
            self._interpolating = False
            self._interp_start_state = None
            self._interp_target_state = None
            self._interp_effects_chain = None
            return False

        # Interpolate and apply
        interp_state = self._interpolate_states(
            self._interp_start_state,
            self._interp_target_state,
            self._interp_progress
        )
        self._last_applied_state = interp_state
        self.apply_state(mixer, interp_state, effects_chain)
        return True

    def _interpolate_states(self, start: Dict, end: Dict, t: float) -> Dict:
        """Interpolate between two states."""
        result = {}

        for key in end.keys():
            if key not in start:
                result[key] = end[key]
                continue

            start_val = start[key]
            end_val = end[key]

            if isinstance(end_val, dict):
                # Recursively interpolate nested dicts
                result[key] = self._interpolate_states(start_val, end_val, t)
            elif isinstance(end_val, bool):
                # Switch booleans at midpoint (must check before int/float since bool is subclass of int)
                result[key] = end_val if t >= 0.5 else start_val
            elif isinstance(end_val, (int, float)):
                # Linear interpolation for numbers
                result[key] = start_val + (end_val - start_val) * t
            else:
                # For strings/other, switch at midpoint
                result[key] = end_val if t >= 0.5 else start_val

        return result

    def is_interpolating(self) -> bool:
        """Check if currently interpolating."""
        return self._interpolating

    def get_interpolation_progress(self) -> float:
        """Get current interpolation progress (0-1)."""
        return self._interp_progress

    def has_preset(self, index: int) -> bool:
        """Check if a preset slot has data."""
        return 0 <= index < self.NUM_PRESETS and self.presets[index] is not None

    def clear_preset(self, index: int):
        """Clear a preset slot."""
        if 0 <= index < self.NUM_PRESETS:
            self.presets[index] = None
            self._save_presets()

    def clear_all_presets(self):
        """Clear all preset slots and remove the presets file."""
        self.presets = {i: None for i in range(self.NUM_PRESETS)}
        # Remove the file entirely for a clean slate
        if self.preset_path.exists():
            try:
                self.preset_path.unlink()
            except IOError as e:
                print(f"Warning: Could not remove presets file: {e}")
