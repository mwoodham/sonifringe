"""
Audio Visualizer Widget
Combined oscilloscope and synth activity display.
"""

import numpy as np
from PyQt6.QtWidgets import QWidget, QVBoxLayout
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPainter, QColor, QPen, QLinearGradient, QFont


class AudioVisualizer(QWidget):
    """Combined oscilloscope and synth activity display."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(140)
        self.setMaximumHeight(180)

        # Oscilloscope data (circular buffer)
        self._buffer_size = 512
        self._waveform = np.zeros(self._buffer_size, dtype=np.float32)
        self._write_pos = 0

        # Synth activity levels (0-1)
        self._synth_levels = {
            'additive': 0.0,
            'waveform': 0.0,
            'fm': 0.0,
            'motion': 0.0
        }

        # Synth colors (cyan/teal/green/amber theme)
        self._synth_colors = {
            'additive': QColor(80, 180, 200),   # Cyan
            'waveform': QColor(100, 200, 140),  # Teal/green
            'fm': QColor(200, 180, 100),        # Amber/gold
            'motion': QColor(160, 120, 200)     # Soft purple
        }

        # Peak hold for synth levels
        self._synth_peaks = {name: 0.0 for name in self._synth_levels}
        self._peak_decay = 0.92

    def update_waveform(self, samples):
        """Update oscilloscope with new audio samples."""
        if samples is None or len(samples) == 0:
            return

        # Downsample if needed to fit buffer
        if len(samples) > self._buffer_size:
            indices = np.linspace(0, len(samples) - 1, self._buffer_size).astype(int)
            samples = samples[indices]

        # Copy samples to buffer
        n = min(len(samples), self._buffer_size)
        self._waveform[:n] = samples[:n]
        self.update()

    def update_synth_levels(self, levels):
        """Update synth activity levels."""
        for name, level in levels.items():
            if name in self._synth_levels:
                self._synth_levels[name] = level
                # Update peak hold
                if level > self._synth_peaks[name]:
                    self._synth_peaks[name] = level
                else:
                    self._synth_peaks[name] *= self._peak_decay
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w = self.width()
        h = self.height()

        # Background
        painter.fillRect(0, 0, w, h, QColor(10, 12, 10))

        # Calculate layout - scope gets more space
        scope_height = int(h * 0.55)
        bars_height = h - scope_height - 4

        # Draw oscilloscope
        self._draw_oscilloscope(painter, 0, 0, w, scope_height)

        # Draw synth activity bars
        self._draw_synth_bars(painter, 0, scope_height + 2, w, bars_height)

    def _draw_oscilloscope(self, painter, x, y, w, h):
        """Draw the oscilloscope waveform."""
        margin = 8

        # Scope background
        painter.fillRect(x + margin, y + margin, w - 2 * margin, h - 2 * margin,
                        QColor(5, 10, 5))

        # Grid lines
        painter.setPen(QColor(20, 35, 20))
        center_y = y + h // 2
        # Horizontal center line
        painter.drawLine(x + margin, center_y, x + w - margin, center_y)
        # Vertical divisions
        for i in range(1, 4):
            div_x = x + margin + (w - 2 * margin) * i // 4
            painter.drawLine(div_x, y + margin, div_x, y + h - margin)

        # Draw waveform
        if np.any(self._waveform != 0):
            pen = QPen(QColor(80, 220, 100))
            pen.setWidth(2)
            painter.setPen(pen)

            draw_w = w - 2 * margin
            draw_h = h - 2 * margin
            scale_y = draw_h / 2.2  # Leave some headroom

            # Draw as connected line segments
            points = []
            for i in range(len(self._waveform)):
                px = x + margin + int(i * draw_w / len(self._waveform))
                py = center_y - int(self._waveform[i] * scale_y)
                py = max(y + margin, min(y + h - margin, py))
                points.append((px, py))

            for i in range(len(points) - 1):
                painter.drawLine(points[i][0], points[i][1],
                               points[i + 1][0], points[i + 1][1])

        # Scope border
        painter.setPen(QColor(40, 60, 40))
        painter.drawRect(x + margin, y + margin, w - 2 * margin - 1, h - 2 * margin - 1)

        # Label
        font = QFont("Menlo", 9)
        painter.setFont(font)
        painter.setPen(QColor(60, 100, 60))
        painter.drawText(x + margin + 4, y + margin + 12, "SCOPE")

    def _draw_synth_bars(self, painter, x, y, w, h):
        """Draw synth activity bars."""
        margin = 8  # Match scope margin
        bar_height = 10
        spacing = 1

        font = QFont("Menlo", 9)
        font.setBold(True)
        painter.setFont(font)

        synth_order = ['additive', 'waveform', 'fm', 'motion']
        synth_labels = {'additive': 'ADD', 'waveform': 'WAV', 'fm': 'FM', 'motion': 'MOT'}

        label_width = 30
        bar_x = x + margin + label_width
        bar_width = w - 2 * margin - label_width - 2

        for i, name in enumerate(synth_order):
            bar_y = y + i * (bar_height + spacing)
            level = self._synth_levels[name]
            peak = self._synth_peaks[name]
            color = self._synth_colors[name]

            # Label
            painter.setPen(color)
            painter.drawText(x + margin, bar_y + bar_height - 3, synth_labels[name])

            # Bar background
            painter.fillRect(bar_x, bar_y, bar_width, bar_height, QColor(15, 20, 15))

            # Level fill with gradient
            fill_width = int(level * bar_width)
            if fill_width > 0:
                gradient = QLinearGradient(bar_x, 0, bar_x + fill_width, 0)
                gradient.setColorAt(0, color.darker(150))
                gradient.setColorAt(1, color)
                painter.fillRect(bar_x, bar_y + 1, fill_width, bar_height - 2, gradient)

            # Peak indicator
            peak_x = bar_x + int(peak * bar_width)
            painter.setPen(QPen(color.lighter(130), 2))
            painter.drawLine(peak_x, bar_y + 1, peak_x, bar_y + bar_height - 2)

            # Bar border
            painter.setPen(QColor(40, 50, 40))
            painter.drawRect(bar_x, bar_y, bar_width - 1, bar_height - 1)
