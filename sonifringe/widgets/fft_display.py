"""
FFT spectrum display widget.
"""

import numpy as np
from PyQt6.QtWidgets import QWidget
from PyQt6.QtGui import QPainter, QPen, QColor, QLinearGradient
from PyQt6.QtCore import Qt


class FFTDisplay(QWidget):
    """Widget to display FFT spectrum as a bar graph."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(55)
        self.setMaximumHeight(80)
        self._magnitudes = np.zeros(64)
        self._num_bins = 64
        self._log_scale = True
        self._peak_hold = None
        self._peak_decay = 0.95

    def update_spectrum(self, magnitudes):
        """Update the FFT magnitudes."""
        # Resample to display bins if needed
        if len(magnitudes) != self._num_bins:
            indices = np.linspace(0, len(magnitudes) - 1, self._num_bins).astype(int)
            magnitudes = magnitudes[indices]

        self._magnitudes = magnitudes.astype(float)

        # Update peak hold (in-place for performance)
        if self._peak_hold is None or len(self._peak_hold) != len(self._magnitudes):
            self._peak_hold = self._magnitudes.copy()
        else:
            # Decay existing peaks, then take max with current (in-place)
            self._peak_hold *= self._peak_decay
            np.maximum(self._magnitudes, self._peak_hold, out=self._peak_hold)

        self.update()

    def set_log_scale(self, enabled):
        """Toggle logarithmic scale."""
        self._log_scale = enabled
        self.update()

    def set_num_bins(self, num_bins):
        """Set number of display bins."""
        self._num_bins = num_bins
        self._magnitudes = np.zeros(num_bins)
        self._peak_hold = None
        self.update()

    def paintEvent(self, event):
        """Draw the FFT spectrum."""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        # Background
        painter.fillRect(self.rect(), QColor(10, 10, 10))

        w = self.width()
        h = self.height()
        margin = 5

        if len(self._magnitudes) == 0:
            return

        # Normalize magnitudes
        mags = self._magnitudes.copy()
        if mags.max() > 0:
            mags = mags / mags.max()

        if self._log_scale:
            # Apply log scale (with floor to avoid -inf)
            mags = np.log10(mags + 0.001)
            mags = (mags + 3) / 3  # Normalize -3 to 0 range to 0 to 1
            mags = np.clip(mags, 0, 1)

        # Draw bars
        bar_width = max(1, (w - 2 * margin) // len(mags) - 1)
        spacing = (w - 2 * margin) / len(mags)

        for i, mag in enumerate(mags):
            x = int(margin + i * spacing)
            bar_height = int(mag * (h - 2 * margin))
            y = h - margin - bar_height

            # Gradient color based on frequency (low=cyan, mid=teal, high=green)
            ratio = i / len(mags)
            if ratio < 0.5:
                # Cyan to teal
                r = int(60 - ratio * 20)
                g = int(180 + ratio * 40)
                b = int(200 - ratio * 60)
            else:
                # Teal to green
                t = (ratio - 0.5) * 2  # 0 to 1 for upper half
                r = int(50 - t * 20)
                g = int(200 + t * 35)
                b = int(170 - t * 130)

            painter.fillRect(x, y, bar_width, bar_height, QColor(r, g, b))

        # Draw peak hold line
        if self._peak_hold is not None:
            peaks = self._peak_hold.copy()
            if peaks.max() > 0:
                peaks = peaks / self._magnitudes.max() if self._magnitudes.max() > 0 else peaks

            if self._log_scale:
                peaks = np.log10(peaks + 0.001)
                peaks = (peaks + 3) / 3
                peaks = np.clip(peaks, 0, 1)

            pen = QPen(QColor(255, 200, 100, 150))
            pen.setWidth(2)
            painter.setPen(pen)

            for i, peak in enumerate(peaks):
                x = int(margin + i * spacing + bar_width / 2)
                y = int(h - margin - peak * (h - 2 * margin))
                painter.drawPoint(x, y)

        # Draw frequency labels
        painter.setPen(QColor(80, 80, 80))
        painter.drawText(margin, h - 2, "Low")
        painter.drawText(w - margin - 30, h - 2, "High")
