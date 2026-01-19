"""Custom widgets for SoniFringe UI."""
from .sliders import LabeledSlider
from .pattern_display import PatternDisplay
from .line_profile import LineProfileDisplay
from .fft_display import FFTDisplay
from .mixer import MixerWidget, ChannelStrip, ChannelMeter
from .midi_checkbox import MidiCheckBox, setup_midi_checkbox

__all__ = [
    'LabeledSlider',
    'PatternDisplay',
    'LineProfileDisplay',
    'FFTDisplay',
    'MixerWidget',
    'ChannelStrip',
    'ChannelMeter',
    'MidiCheckBox',
    'setup_midi_checkbox',
]
