"""Custom widgets for SoniFringe UI."""
from .sliders import LabeledSlider
from .pattern_display import PatternDisplay
from .line_profile import LineProfileDisplay
from .fft_display import FFTDisplay
from .mixer import MixerWidget, ChannelStrip, ChannelMeter
from .midi_checkbox import MidiCheckBox, MidiButton, setup_midi_checkbox
from .analysis_terminal import AnalysisTerminal
from .audio_visualizer import AudioVisualizer

__all__ = [
    'LabeledSlider',
    'PatternDisplay',
    'LineProfileDisplay',
    'FFTDisplay',
    'MixerWidget',
    'ChannelStrip',
    'ChannelMeter',
    'MidiCheckBox',
    'MidiButton',
    'setup_midi_checkbox',
    'AnalysisTerminal',
    'AudioVisualizer',
]
