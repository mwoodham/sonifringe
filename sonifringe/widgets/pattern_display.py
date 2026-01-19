"""
Pattern display widget for showing interference patterns.
"""

import numpy as np
from PyQt6.QtWidgets import QLabel
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QImage, QPixmap


class PatternDisplay(QLabel):
    """Widget to display the interference pattern."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(400, 400)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setStyleSheet("background-color: #000000;")
        self._line_position = 0.5
        self._show_line = True
        self._current_pattern = None

    def update_pattern(self, pattern):
        """Update the displayed pattern."""
        self._current_pattern = pattern
        height, width = pattern.shape

        # Create RGB image to draw analysis line
        if self._show_line:
            rgb = np.stack([pattern, pattern, pattern], axis=-1).copy()
            # Draw horizontal line indicator
            line_row = int(self._line_position * height)
            line_row = np.clip(line_row, 0, height - 1)
            rgb[line_row, :, 0] = 100  # Red tint for line
            rgb[line_row, :, 1] = 150
            rgb[line_row, :, 2] = 200

            image = QImage(rgb.data, width, height, 3 * width,
                          QImage.Format.Format_RGB888)
        else:
            image = QImage(pattern.data, width, height, width,
                          QImage.Format.Format_Grayscale8)

        # Scale to fill widget while maintaining aspect ratio (crops edges if needed)
        pixmap = QPixmap.fromImage(image)
        scaled = pixmap.scaled(self.size(), Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                               Qt.TransformationMode.SmoothTransformation)
        # Crop to widget size if larger
        if scaled.width() > self.width() or scaled.height() > self.height():
            x = (scaled.width() - self.width()) // 2
            y = (scaled.height() - self.height()) // 2
            scaled = scaled.copy(x, y, self.width(), self.height())
        self.setPixmap(scaled)

    def set_line_position(self, position):
        """Set the analysis line position."""
        self._line_position = position
        # Refresh display if we have a pattern
        if self._current_pattern is not None:
            self.update_pattern(self._current_pattern)

    def set_show_line(self, show):
        """Toggle line visibility."""
        self._show_line = show
        if self._current_pattern is not None:
            self.update_pattern(self._current_pattern)

    def get_line_position(self):
        """Get the current line position."""
        return self._line_position
