"""
Mixer Widget
4-channel mixer UI with faders, meters, and controls.
Includes MIDI mapping support for faders.
"""

import math
import numpy as np
from typing import Optional
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QSlider, QFrame, QGroupBox
)
from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QPainter, QColor, QLinearGradient, QMouseEvent


class ChannelMeter(QWidget):
    """Vertical LED-style level meter."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumWidth(12)
        self.setMaximumWidth(16)
        self.setMinimumHeight(100)
        self._level = 0.0
        self._peak = 0.0
        self._peak_hold = 0

    def set_level(self, level):
        """Set current level (0-1)."""
        self._level = np.clip(level, 0, 1)
        if level > self._peak:
            self._peak = level
            self._peak_hold = 30  # Hold for 30 frames
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w = self.width()
        h = self.height()

        # Background
        painter.fillRect(0, 0, w, h, QColor(20, 20, 20))

        # Level bar with gradient
        level_height = int(self._level * h)
        if level_height > 0:
            gradient = QLinearGradient(0, h, 0, 0)
            gradient.setColorAt(0.0, QColor(60, 120, 180))
            gradient.setColorAt(0.6, QColor(80, 160, 100))
            gradient.setColorAt(0.85, QColor(180, 160, 60))
            gradient.setColorAt(1.0, QColor(200, 80, 80))

            painter.fillRect(1, h - level_height, w - 2, level_height, gradient)

        # Peak indicator
        if self._peak_hold > 0:
            peak_y = int(h - self._peak * h)
            painter.fillRect(1, peak_y, w - 2, 2, QColor(255, 200, 100))
            self._peak_hold -= 1
            if self._peak_hold <= 0:
                self._peak *= 0.95


class ChannelStrip(QWidget):
    """Single mixer channel strip with fader, meter, mute/solo and MIDI support."""

    levelChanged = pyqtSignal(str, float)
    muteChanged = pyqtSignal(str, bool)
    soloChanged = pyqtSignal(str, bool)
    midiMappingRequested = pyqtSignal(str)
    midiMappingCleared = pyqtSignal(str)

    def __init__(self, name, display_name, color, parent=None):
        super().__init__(parent)
        self.name = name
        self.color = color

        # MIDI mapping state
        self._midi_param_id: Optional[str] = None
        self._midi_learn_mode = False
        self._midi_awaiting_cc = False
        self._midi_mapped = False
        self._pulse_timer: Optional[QTimer] = None
        self._pulse_state = 0

        layout = QVBoxLayout(self)
        layout.setContentsMargins(2, 4, 2, 4)
        layout.setSpacing(4)

        # Channel label
        self.channel_label = QLabel(display_name)
        self.channel_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.channel_label.setStyleSheet(f"color: {color}; font-weight: bold; font-size: 10px;")
        layout.addWidget(self.channel_label)

        # Fader and meter row
        fader_row = QHBoxLayout()
        fader_row.setSpacing(2)

        # Meter
        self.meter = ChannelMeter()
        fader_row.addWidget(self.meter)

        # Fader
        self.fader = QSlider(Qt.Orientation.Vertical)
        self.fader.setMinimum(0)
        self.fader.setMaximum(100)
        self.fader.setValue(70)
        self.fader.setMinimumHeight(100)
        self.fader.valueChanged.connect(self._on_fader_changed)
        fader_row.addWidget(self.fader)

        layout.addLayout(fader_row)

        # Level display
        self.level_label = QLabel("0.70")
        self.level_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.level_label.setStyleSheet("color: #666; font-family: 'Menlo', 'Monaco', 'Courier New'; font-size: 9px;")
        layout.addWidget(self.level_label)

        # Mute/Solo buttons
        button_row = QHBoxLayout()
        button_row.setSpacing(2)

        self.mute_btn = QPushButton("M")
        self.mute_btn.setCheckable(True)
        self.mute_btn.setMaximumWidth(24)
        self.mute_btn.setStyleSheet("""
            QPushButton { background: #333; color: #888; border: none; border-radius: 2px; padding: 2px; }
            QPushButton:checked { background: #a33; color: #fff; }
        """)
        self.mute_btn.toggled.connect(lambda v: self.muteChanged.emit(self.name, v))
        button_row.addWidget(self.mute_btn)

        self.solo_btn = QPushButton("S")
        self.solo_btn.setCheckable(True)
        self.solo_btn.setMaximumWidth(24)
        self.solo_btn.setStyleSheet("""
            QPushButton { background: #333; color: #888; border: none; border-radius: 2px; padding: 2px; }
            QPushButton:checked { background: #3a3; color: #fff; }
        """)
        self.solo_btn.toggled.connect(lambda v: self.soloChanged.emit(self.name, v))
        button_row.addWidget(self.solo_btn)

        layout.addLayout(button_row)

    def _on_fader_changed(self, value):
        level = value / 100.0
        self.level_label.setText(f"{level:.2f}")
        self.levelChanged.emit(self.name, level)

    def set_level(self, level):
        """Set fader level (0-1)."""
        self.fader.blockSignals(True)
        self.fader.setValue(int(level * 100))
        self.level_label.setText(f"{level:.2f}")
        self.fader.blockSignals(False)

    def set_meter_level(self, level):
        """Update meter display."""
        self.meter.set_level(level)

    # ─────────────────────────────────────────────────────────────────
    # MIDI Mapping Methods
    # ─────────────────────────────────────────────────────────────────

    def setMidiParamId(self, param_id: str):
        """Set parameter ID for MIDI mapping."""
        self._midi_param_id = param_id

    def getMidiParamId(self) -> Optional[str]:
        """Get the parameter ID."""
        return self._midi_param_id

    def setMidiLearnMode(self, active: bool):
        """Enable/disable global MIDI learn mode."""
        self._midi_learn_mode = active
        self._update_midi_style()

        if active:
            self.setCursor(Qt.CursorShape.PointingHandCursor)
        else:
            self.setCursor(Qt.CursorShape.ArrowCursor)
            if self._midi_awaiting_cc:
                self._midi_awaiting_cc = False
                self._stop_pulse_animation()
                self._update_midi_style()

    def setMidiAwaitingCC(self, awaiting: bool):
        """Set whether this widget is waiting for CC input."""
        self._midi_awaiting_cc = awaiting

        if awaiting:
            self._start_pulse_animation()
        else:
            self._stop_pulse_animation()
            self._update_midi_style()

    def setMidiMapped(self, mapped: bool):
        """Set whether this widget has a MIDI mapping."""
        self._midi_mapped = mapped
        self._update_midi_style()

    def isMidiMapped(self) -> bool:
        """Check if this widget has a MIDI mapping."""
        return self._midi_mapped

    def setMidiValue(self, midi_value: int):
        """Apply MIDI CC value (0-127) to fader.
        Respects enabled state - MIDI is ignored when widget is disabled.
        """
        # Don't apply MIDI if widget is disabled
        if not self.isEnabled():
            return

        normalized = midi_value / 127.0
        level = normalized  # Fader is 0-1

        self.fader.blockSignals(True)
        self.set_level(level)
        self.fader.blockSignals(False)

        # Emit for synth update
        self.levelChanged.emit(self.name, level)

    def _update_midi_style(self):
        """Update visual style based on MIDI state - only on label."""
        if self._midi_awaiting_cc:
            pass  # Animation handles this
        elif self._midi_mapped:
            self.channel_label.setStyleSheet(
                f"color: {self.color}; font-weight: bold; font-size: 10px; "
                f"border-left: 3px solid #6a8aaa; padding-left: 2px;"
            )
        elif self._midi_learn_mode:
            self.channel_label.setStyleSheet(
                f"color: {self.color}; font-weight: bold; font-size: 10px; "
                f"border: 1px dashed #888888; border-radius: 2px; padding: 1px;"
            )
        else:
            self.channel_label.setStyleSheet(
                f"color: {self.color}; font-weight: bold; font-size: 10px;"
            )

    def _start_pulse_animation(self):
        """Start pulsing animation for awaiting state."""
        if self._pulse_timer is None:
            self._pulse_timer = QTimer(self)
            self._pulse_timer.timeout.connect(self._update_pulse)
        self._pulse_state = 0
        self._pulse_timer.start(50)

    def _stop_pulse_animation(self):
        """Stop pulsing animation."""
        if self._pulse_timer is not None:
            self._pulse_timer.stop()
        self._pulse_state = 0
        self.channel_label.setStyleSheet(
            f"color: {self.color}; font-weight: bold; font-size: 10px;"
        )

    def _update_pulse(self):
        """Update pulse animation state - only on label."""
        self._pulse_state = (self._pulse_state + 1) % 40
        opacity = 0.3 + 0.7 * (0.5 + 0.5 * math.sin(self._pulse_state * math.pi / 20))
        r, g, b = 74, 159, 255
        self.channel_label.setStyleSheet(
            f"color: {self.color}; font-weight: bold; font-size: 10px; "
            f"border: 2px solid rgba({r}, {g}, {b}, {opacity}); "
            f"border-radius: 2px; "
            f"background-color: rgba({r}, {g}, {b}, {opacity * 0.1});"
        )

    def mousePressEvent(self, event: QMouseEvent):
        """Handle mouse press for MIDI learn mode."""
        if self._midi_learn_mode and self._midi_param_id:
            if event.button() == Qt.MouseButton.RightButton:
                self.midiMappingCleared.emit(self._midi_param_id)
                event.accept()
                return
            elif event.button() == Qt.MouseButton.LeftButton:
                self.midiMappingRequested.emit(self._midi_param_id)
                event.accept()
                return

        super().mousePressEvent(event)


class MasterFaderWidget(QWidget):
    """Master fader with MIDI support."""

    valueChanged = pyqtSignal(float)
    midiMappingRequested = pyqtSignal(str)
    midiMappingCleared = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)

        # MIDI mapping state
        self._midi_param_id: Optional[str] = None
        self._midi_learn_mode = False
        self._midi_awaiting_cc = False
        self._midi_mapped = False
        self._pulse_timer: Optional[QTimer] = None
        self._pulse_state = 0

        layout = QVBoxLayout(self)
        layout.setContentsMargins(2, 4, 2, 4)
        layout.setSpacing(4)

        # Label
        self.label = QLabel("MSTR")
        self.label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.label.setStyleSheet("color: #e0e0e0; font-weight: bold; font-size: 10px;")
        layout.addWidget(self.label)

        # Fader and meter row
        fader_row = QHBoxLayout()
        fader_row.setSpacing(2)

        self.meter = ChannelMeter()
        fader_row.addWidget(self.meter)

        self.fader = QSlider(Qt.Orientation.Vertical)
        self.fader.setMinimum(0)
        self.fader.setMaximum(100)
        self.fader.setValue(80)
        self.fader.setMinimumHeight(100)
        self.fader.valueChanged.connect(self._on_fader_changed)
        fader_row.addWidget(self.fader)

        layout.addLayout(fader_row)

        # Level display
        self.level_label = QLabel("0.80")
        self.level_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.level_label.setStyleSheet("color: #888; font-family: 'Menlo', 'Monaco', 'Courier New'; font-size: 9px;")
        layout.addWidget(self.level_label)

    def _on_fader_changed(self, value):
        level = value / 100.0
        self.level_label.setText(f"{level:.2f}")
        self.valueChanged.emit(level)

    def set_level(self, level):
        """Set fader level (0-1)."""
        self.fader.blockSignals(True)
        self.fader.setValue(int(level * 100))
        self.level_label.setText(f"{level:.2f}")
        self.fader.blockSignals(False)

    def set_meter_level(self, level):
        """Update meter display."""
        self.meter.set_level(level)

    # ─────────────────────────────────────────────────────────────────
    # MIDI Mapping Methods
    # ─────────────────────────────────────────────────────────────────

    def setMidiParamId(self, param_id: str):
        self._midi_param_id = param_id

    def getMidiParamId(self) -> Optional[str]:
        return self._midi_param_id

    def setMidiLearnMode(self, active: bool):
        self._midi_learn_mode = active
        self._update_midi_style()

        if active:
            self.setCursor(Qt.CursorShape.PointingHandCursor)
        else:
            self.setCursor(Qt.CursorShape.ArrowCursor)
            if self._midi_awaiting_cc:
                self._midi_awaiting_cc = False
                self._stop_pulse_animation()
                self._update_midi_style()

    def setMidiAwaitingCC(self, awaiting: bool):
        self._midi_awaiting_cc = awaiting

        if awaiting:
            self._start_pulse_animation()
        else:
            self._stop_pulse_animation()
            self._update_midi_style()

    def setMidiMapped(self, mapped: bool):
        self._midi_mapped = mapped
        self._update_midi_style()

    def isMidiMapped(self) -> bool:
        return self._midi_mapped

    def setMidiValue(self, midi_value: int):
        """Apply MIDI CC value (0-127) to fader.
        Respects enabled state - MIDI is ignored when widget is disabled.
        """
        # Don't apply MIDI if widget is disabled
        if not self.isEnabled():
            return

        normalized = midi_value / 127.0

        self.fader.blockSignals(True)
        self.set_level(normalized)
        self.fader.blockSignals(False)

        self.valueChanged.emit(normalized)

    def _update_midi_style(self):
        """Update visual style based on MIDI state - only on label."""
        if self._midi_awaiting_cc:
            pass
        elif self._midi_mapped:
            self.label.setStyleSheet(
                "color: #e0e0e0; font-weight: bold; font-size: 10px; "
                "border-left: 3px solid #6a8aaa; padding-left: 2px;"
            )
        elif self._midi_learn_mode:
            self.label.setStyleSheet(
                "color: #e0e0e0; font-weight: bold; font-size: 10px; "
                "border: 1px dashed #888888; border-radius: 2px; padding: 1px;"
            )
        else:
            self.label.setStyleSheet(
                "color: #e0e0e0; font-weight: bold; font-size: 10px;"
            )

    def _start_pulse_animation(self):
        if self._pulse_timer is None:
            self._pulse_timer = QTimer(self)
            self._pulse_timer.timeout.connect(self._update_pulse)
        self._pulse_state = 0
        self._pulse_timer.start(50)

    def _stop_pulse_animation(self):
        if self._pulse_timer is not None:
            self._pulse_timer.stop()
        self._pulse_state = 0
        self.label.setStyleSheet(
            "color: #e0e0e0; font-weight: bold; font-size: 10px;"
        )

    def _update_pulse(self):
        self._pulse_state = (self._pulse_state + 1) % 40
        opacity = 0.3 + 0.7 * (0.5 + 0.5 * math.sin(self._pulse_state * math.pi / 20))
        r, g, b = 74, 159, 255
        self.label.setStyleSheet(
            f"color: #e0e0e0; font-weight: bold; font-size: 10px; "
            f"border: 2px solid rgba({r}, {g}, {b}, {opacity}); "
            f"border-radius: 2px; "
            f"background-color: rgba({r}, {g}, {b}, {opacity * 0.1});"
        )

    def mousePressEvent(self, event: QMouseEvent):
        if self._midi_learn_mode and self._midi_param_id:
            if event.button() == Qt.MouseButton.RightButton:
                self.midiMappingCleared.emit(self._midi_param_id)
                event.accept()
                return
            elif event.button() == Qt.MouseButton.LeftButton:
                self.midiMappingRequested.emit(self._midi_param_id)
                event.accept()
                return

        super().mousePressEvent(event)


class MixerWidget(QWidget):
    """Complete 4-channel mixer widget with MIDI support."""

    levelChanged = pyqtSignal(str, float)
    muteChanged = pyqtSignal(str, bool)
    soloChanged = pyqtSignal(str, bool)
    masterChanged = pyqtSignal(float)

    def __init__(self, parent=None):
        super().__init__(parent)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        # Title
        title = QLabel("MIXER")
        title.setStyleSheet("color: #555; font-weight: bold; font-size: 11px;")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)

        # Channel strips
        channels_layout = QHBoxLayout()
        channels_layout.setSpacing(2)

        # Define channels with colors
        channel_info = [
            ('additive', 'ADD', '#6a9fd4'),
            ('waveform', 'WAVE', '#7dba7d'),
            ('fm', 'FM', '#d4a76a'),
            ('motion', 'MOT', '#b87dd4')
        ]

        self.channels = {}
        for name, display, color in channel_info:
            strip = ChannelStrip(name, display, color)
            strip.levelChanged.connect(self.levelChanged)
            strip.muteChanged.connect(self.muteChanged)
            strip.soloChanged.connect(self.soloChanged)
            self.channels[name] = strip
            channels_layout.addWidget(strip)

        # Separator
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.VLine)
        sep.setStyleSheet("background: #333;")
        channels_layout.addWidget(sep)

        # Master channel
        self.master = MasterFaderWidget()
        self.master.valueChanged.connect(self.masterChanged)
        channels_layout.addWidget(self.master)

        layout.addLayout(channels_layout)

    def set_channel_level(self, channel, level):
        """Set a channel's fader level."""
        if channel in self.channels:
            self.channels[channel].set_level(level)

    def set_master_level(self, level):
        """Set master fader level."""
        self.master.set_level(level)

    def update_meters(self, channel_levels, master_level):
        """Update all meter displays."""
        for name, level in channel_levels.items():
            if name in self.channels:
                self.channels[name].set_meter_level(level)
        self.master.set_meter_level(master_level)

    def get_levels(self):
        """Get all current fader levels."""
        return {
            name: strip.fader.value() / 100.0
            for name, strip in self.channels.items()
        }

    def get_midi_widgets(self):
        """Return all MIDI-mappable widgets (channel strips + master)."""
        widgets = {
            f'mixer_{name}': strip
            for name, strip in self.channels.items()
        }
        widgets['mixer_master'] = self.master
        return widgets
