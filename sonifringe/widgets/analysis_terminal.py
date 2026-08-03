"""
Analysis Terminal Widget
Displays analysis metrics in a compact retro terminal style.
"""

from PyQt6.QtWidgets import QWidget
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont, QPainter, QColor


class AnalysisTerminal(QWidget):
    """Compact terminal-style display of analysis metrics."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(30)
        self.setMaximumHeight(36)

        # Metrics
        self._spacing = 0.0
        self._contrast = 0.0
        self._centroid = 0.0
        self._num_peaks = 0
        self._visibility = 0.0

    def update_metrics(self, spacing, contrast, centroid, num_peaks, visibility=0.0):
        """Update displayed metrics."""
        self._spacing = spacing
        self._contrast = contrast
        self._centroid = centroid
        self._num_peaks = num_peaks
        self._visibility = visibility
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w = self.width()
        h = self.height()

        # Dark terminal background
        painter.fillRect(0, 0, w, h, QColor(8, 12, 8))

        # Subtle scanline effect
        painter.setPen(QColor(0, 0, 0, 30))
        for y in range(0, h, 3):
            painter.drawLine(0, y, w, y)

        # Border
        painter.setPen(QColor(40, 60, 40))
        painter.drawRect(0, 0, w - 1, h - 1)

        # Set monospace font (~25% larger than before for readability)
        font = QFont("Menlo", 11)
        font.setStyleHint(QFont.StyleHint.Monospace)
        painter.setFont(font)

        y = h // 2 + 4  # Center vertically

        # Fixed column positions so segments never shift left/right as values
        # change width (e.g. spacing crossing 1000px). Each metric is anchored.
        COL_HEADER = 8
        COL_SPACING = 26
        COL_CONTRAST = 220
        COL_BAR = 372
        COL_PEAKS = 452
        COL_VIS = 580

        # Header indicator
        painter.setPen(QColor(60, 100, 60))
        painter.drawText(COL_HEADER, y, "▌")

        # Spacing (clamped so the field can't grow without bound)
        painter.setPen(QColor(80, 200, 160))
        spacing = min(max(self._spacing, 0.0), 99999.0)
        painter.drawText(COL_SPACING, y, f"SPACING {spacing:6.1f}px")

        # Contrast with color coding
        if self._contrast > 0.5:
            painter.setPen(QColor(80, 220, 120))  # Green
        elif self._contrast > 0.25:
            painter.setPen(QColor(220, 200, 80))  # Yellow
        else:
            painter.setPen(QColor(220, 100, 80))  # Red/orange

        contrast_pct = self._contrast * 100
        painter.drawText(COL_CONTRAST, y, f"CONTRAST {contrast_pct:4.0f}%")

        # Small contrast bar
        bar_width = 60
        bar_height = 8
        bar_y = y - bar_height + 1
        painter.fillRect(COL_BAR, bar_y, bar_width, bar_height, QColor(20, 30, 20))
        fill_width = int(self._contrast * bar_width)
        if self._contrast > 0.5:
            bar_color = QColor(80, 200, 120)
        elif self._contrast > 0.25:
            bar_color = QColor(200, 180, 80)
        else:
            bar_color = QColor(200, 100, 80)
        painter.fillRect(COL_BAR, bar_y, fill_width, bar_height, bar_color)

        # Peaks detected
        painter.setPen(QColor(100, 180, 200))
        painter.drawText(COL_PEAKS, y, f"PEAKS {self._num_peaks:3d}")

        # Spectral fringe visibility (purity) - distinct violet so it reads as a
        # separate metric. Not wired to audio yet; shown for reference.
        painter.setPen(QColor(170, 140, 220))
        vis_pct = self._visibility * 100
        painter.drawText(COL_VIS, y, f"VIS {vis_pct:3.0f}%")
