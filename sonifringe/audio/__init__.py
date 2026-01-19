"""Audio synthesis module for sonification."""
from .engine import AudioEngine
from .additive import AdditiveSynth
from .waveform import WaveformSynth
from .fm import FMSynth
from .motion import MotionSynth
from .mixer import Mixer
from .presets import PresetManager
from .utils import generate_waveform, PitchSpacingMixin

__all__ = [
    'AudioEngine',
    'AdditiveSynth',
    'WaveformSynth',
    'FMSynth',
    'MotionSynth',
    'Mixer',
    'PresetManager',
    'generate_waveform',
    'PitchSpacingMixin',
]
