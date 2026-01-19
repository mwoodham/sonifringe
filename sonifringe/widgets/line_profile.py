"""
Line profile display widget for showing extracted intensity profiles.
"""

import numpy as np
from PyQt6.QtWidgets import QWidget
from PyQt6.QtGui import QPainter, QPen, QColor


class LineProfileDisplay(QWidget):
    """Widget to display the extracted line profile."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(100)
        self.setMaximumHeight(150)
        self._line_data = np.zeros(512)

    def update_line(self, line_data):
        """Update the line profile data."""
        self._line_data = line_data.astype(float)
        self.update()

    def get_line_data(self):
        """Get the current line data."""
        return self._line_data

    def paintEvent(self, event):
        """Draw the line profile."""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        # Background
        painter.fillRect(self.rect(), QColor(10, 10, 10))

        # Draw grid
        pen = QPen(QColor(40, 40, 40))
        painter.setPen(pen)
        for i in range(1, 4):
            y = int(self.height() * i / 4)
            painter.drawLine(0, y, self.width(), y)

        # Draw line profile
        if len(self._line_data) > 0:
            pen = QPen(QColor(100, 150, 200))
            pen.setWidth(1)
            painter.setPen(pen)

            # Normalize and scale
            data = self._line_data
            if data.max() > data.min():
                data = (data - data.min()) / (data.max() - data.min())
            else:
                data = np.zeros_like(data) + 0.5

            # Draw as polyline
            w = self.width()
            h = self.height()
            margin = 10

            points = []
            for i, val in enumerate(data):
                x = int(i * w / len(data))
                y = int(h - margin - val * (h - 2 * margin))
                points.append((x, y))

            for i in range(len(points) - 1):
                painter.drawLine(points[i][0], points[i][1],
                               points[i+1][0], points[i+1][1])
