"""
Mixer Widget
4-channel mixer UI with faders, meters, and controls.
"""

import numpy as np
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QSlider, QFrame, QGroupBox
)
from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QPainter, QColor, QLinearGradient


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
    """Single mixer channel strip with fader, meter, mute/solo."""

    levelChanged = pyqtSignal(str, float)
    muteChanged = pyqtSignal(str, bool)
    soloChanged = pyqtSignal(str, bool)

    def __init__(self, name, display_name, color, parent=None):
        super().__init__(parent)
        self.name = name
        self.color = color

        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(4)

        # Channel label
        label = QLabel(display_name)
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        label.setStyleSheet(f"color: {color}; font-weight: bold; font-size: 10px;")
        layout.addWidget(label)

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


class MixerWidget(QWidget):
    """Complete 4-channel mixer widget."""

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
        channels_layout.setSpacing(4)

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
        master_layout = QVBoxLayout()
        master_layout.setSpacing(4)

        master_label = QLabel("MSTR")
        master_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        master_label.setStyleSheet("color: #e0e0e0; font-weight: bold; font-size: 10px;")
        master_layout.addWidget(master_label)

        master_fader_row = QHBoxLayout()
        self.master_meter = ChannelMeter()
        master_fader_row.addWidget(self.master_meter)

        self.master_fader = QSlider(Qt.Orientation.Vertical)
        self.master_fader.setMinimum(0)
        self.master_fader.setMaximum(100)
        self.master_fader.setValue(80)
        self.master_fader.setMinimumHeight(100)
        self.master_fader.valueChanged.connect(
            lambda v: self.masterChanged.emit(v / 100.0))
        master_fader_row.addWidget(self.master_fader)
        master_layout.addLayout(master_fader_row)

        self.master_label = QLabel("0.80")
        self.master_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.master_label.setStyleSheet("color: #888; font-family: 'Menlo', 'Monaco', 'Courier New'; font-size: 9px;")
        master_layout.addWidget(self.master_label)

        self.master_fader.valueChanged.connect(
            lambda v: self.master_label.setText(f"{v/100:.2f}"))

        channels_layout.addLayout(master_layout)
        layout.addLayout(channels_layout)

    def set_channel_level(self, channel, level):
        """Set a channel's fader level."""
        if channel in self.channels:
            self.channels[channel].set_level(level)

    def update_meters(self, channel_levels, master_level):
        """Update all meter displays."""
        for name, level in channel_levels.items():
            if name in self.channels:
                self.channels[name].set_meter_level(level)
        self.master_meter.set_level(master_level)

    def get_levels(self):
        """Get all current fader levels."""
        return {
            name: strip.fader.value() / 100.0
            for name, strip in self.channels.items()
        }
