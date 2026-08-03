"""
Pattern display widget for showing interference patterns.
"""

import numpy as np
from PyQt6.QtWidgets import QWidget
from PyQt6.QtCore import Qt, QPointF
from PyQt6.QtGui import (QImage, QPixmap, QPainter, QPen, QColor,
                         QLinearGradient, QBrush)


class PatternDisplay(QWidget):
    """Widget to display the interference pattern."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(400, 200)
        self._line_position = 0.5
        self._show_line = True
        self._current_pattern = None
        self._current_pixmap = None
        self._fringe_peaks = None  # Peak positions for markers (in image coordinates)
        self._contrast = 0.5  # For color-coding the line
        self._image_width = 0  # Original image width for scaling peaks
        self._image_height = 0  # Original image height for scaling
        self._scale_x = 1.0  # Scale factor from image to widget
        self._scale_y = 1.0  # Scale factor Y
        self._offset_x = 0  # Crop offset X
        self._offset_y = 0  # Crop offset Y

    def update_pattern(self, pattern):
        """Update the displayed pattern."""
        self._current_pattern = pattern
        height, width = pattern.shape
        self._image_width = width
        self._image_height = height

        # The pattern is shown as-is; the analysis line and peak markers are drawn
        # as antialiased overlays in paintEvent (gradient line + glowing peaks).
        image = QImage(pattern.data, width, height, width,
                       QImage.Format.Format_Grayscale8)

        # Scale to fill widget while maintaining aspect ratio (crops edges if needed)
        pixmap = QPixmap.fromImage(image)
        scaled = pixmap.scaled(self.size(), Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                               Qt.TransformationMode.SmoothTransformation)

        # Calculate scale and offset for peak marker positioning
        self._scale_x = scaled.width() / width
        self._scale_y = scaled.height() / height

        # Crop to widget size if larger
        if scaled.width() > self.width() or scaled.height() > self.height():
            x = (scaled.width() - self.width()) // 2
            y = (scaled.height() - self.height()) // 2
            self._offset_x = x  # Store the crop offset
            self._offset_y = y  # Store the y crop offset
            scaled = scaled.copy(x, y, self.width(), self.height())
        else:
            self._offset_x = 0
            self._offset_y = 0

        self._current_pixmap = scaled
        self.update()

    def _line_color(self):
        """Line/marker colour coded by contrast (green=good, orange=low)."""
        if self._contrast > 0.5:
            return QColor(90, 230, 200)   # good: cyan/green
        elif self._contrast > 0.25:
            return QColor(225, 205, 95)   # medium: yellow
        return QColor(235, 135, 75)       # low: orange/red

    def paintEvent(self, event):
        """Paint the pattern and overlay the analysis line and peak markers."""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        # Draw background
        painter.fillRect(self.rect(), QColor(0, 0, 0))

        if not self._current_pixmap:
            return

        # Draw the pixmap centered
        x = (self.width() - self._current_pixmap.width()) // 2
        y = (self.height() - self._current_pixmap.height()) // 2
        painter.drawPixmap(x, y, self._current_pixmap)

        if not self._show_line or self._current_pattern is None:
            return

        # Line Y position in widget coordinates (accounting for scale + crop offset)
        line_y = int(self._line_position * self._image_height * self._scale_y
                     - self._offset_y) + y
        w = self.width()
        color = self._line_color()
        r, g, b = color.red(), color.green(), color.blue()

        # Horizontal line with a centre-bright gradient that fades to the L/R edges,
        # so the eye is drawn to the middle of the scan line where the action is.
        grad = QLinearGradient(0, 0, w, 0)
        grad.setColorAt(0.0, QColor(r, g, b, 0))
        grad.setColorAt(0.15, QColor(r, g, b, 50))
        grad.setColorAt(0.5, QColor(r, g, b, 255))
        grad.setColorAt(0.85, QColor(r, g, b, 50))
        grad.setColorAt(1.0, QColor(r, g, b, 0))
        brush = QBrush(grad)

        # Soft wide glow underneath, then a crisp core line on top.
        glow_pen = QPen(brush, 11)
        glow_pen.setCapStyle(Qt.PenCapStyle.FlatCap)
        painter.setOpacity(0.30)
        painter.setPen(glow_pen)
        painter.drawLine(0, line_y, w, line_y)

        core_pen = QPen(brush, 3)
        core_pen.setCapStyle(Qt.PenCapStyle.FlatCap)
        painter.setOpacity(1.0)
        painter.setPen(core_pen)
        painter.drawLine(0, line_y, w, line_y)

        # Peak markers: vertical orange spikes that sharpen (fade) at top and bottom,
        # echoing the scan line's gradient. Orange is complementary to the cyan line,
        # so the peaks read clearly against both the line and the monochrome image.
        tick_len = 23  # half-length of each spike in pixels
        rr, gg, bb = 255, 155, 30  # amber-orange
        if self._fringe_peaks is not None and len(self._fringe_peaks) > 0:
            for peak_x_img in self._fringe_peaks:
                px = peak_x_img * self._scale_x - self._offset_x + x
                if not (0 <= px < w):
                    continue
                ix = int(px)

                # Vertical gradient: transparent at the ends, solid at the line.
                vgrad = QLinearGradient(0, line_y - tick_len, 0, line_y + tick_len)
                vgrad.setColorAt(0.0, QColor(rr, gg, bb, 0))
                vgrad.setColorAt(0.5, QColor(rr, gg, bb, 255))
                vgrad.setColorAt(1.0, QColor(rr, gg, bb, 0))
                vbrush = QBrush(vgrad)

                # Soft wide glow, then a crisp core spike.
                glow_pen = QPen(vbrush, 6)
                glow_pen.setCapStyle(Qt.PenCapStyle.FlatCap)
                painter.setOpacity(0.30)
                painter.setPen(glow_pen)
                painter.drawLine(ix, line_y - tick_len, ix, line_y + tick_len)

                spike_pen = QPen(vbrush, 2)
                spike_pen.setCapStyle(Qt.PenCapStyle.FlatCap)
                painter.setOpacity(1.0)
                painter.setPen(spike_pen)
                painter.drawLine(ix, line_y - tick_len, ix, line_y + tick_len)

                # Small bright focal dot on the line.
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor(255, 200, 110))
                painter.drawEllipse(QPointF(px, line_y), 2.6, 2.6)

        painter.setOpacity(1.0)

    def set_line_position(self, position):
        """Set the analysis line position."""
        self._line_position = position
        # Line is an overlay now, so just repaint (no image rescale needed).
        self.update()

    def set_show_line(self, show):
        """Toggle line visibility."""
        self._show_line = show
        self.update()

    def get_line_position(self):
        """Get the current line position."""
        return self._line_position

    def set_fringe_peaks(self, peaks):
        """Set the fringe peak positions for marker display."""
        self._fringe_peaks = peaks
        self.update()

    def set_contrast(self, contrast):
        """Set the contrast value for line color-coding."""
        self._contrast = contrast
