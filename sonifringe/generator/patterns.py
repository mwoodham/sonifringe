"""
Interference Pattern Generator
Generates synthetic interference patterns for testing and simulation.
"""

import numpy as np
from ..config import (
    PATTERN_WIDTH, PATTERN_HEIGHT, DEFAULT_FRINGE_SPACING,
    DEFAULT_CONTRAST, DEFAULT_BEAM_WIDTH, DEFAULT_CENTER
)


class InterferenceGenerator:
    """Generates synthetic interference patterns for testing and simulation."""

    def __init__(self, width=PATTERN_WIDTH, height=PATTERN_HEIGHT):
        self.width = width
        self.height = height

        # Pre-compute coordinate grids
        self._update_grids()

        # Pattern parameters
        self.pattern_type = 'circular'  # 'circular', 'linear', 'newton_rings'
        self.fringe_spacing = DEFAULT_FRINGE_SPACING
        self.contrast = DEFAULT_CONTRAST
        self.center_x = DEFAULT_CENTER
        self.center_y = DEFAULT_CENTER
        self.phase = 0.0
        self.tilt_x = 0.0
        self.tilt_y = 0.0
        self.beam_width = DEFAULT_BEAM_WIDTH
        self.noise_level = 0.0
        self.defocus = 0.0

    def _update_grids(self):
        """Pre-compute coordinate grids for pattern generation."""
        # Scale coordinates by aspect ratio to keep circles circular
        aspect = self.width / self.height
        x = np.linspace(-aspect, aspect, self.width)
        y = np.linspace(-1, 1, self.height)
        self.X, self.Y = np.meshgrid(x, y)

    def set_resolution(self, width, height):
        """Update pattern resolution."""
        if width != self.width or height != self.height:
            self.width = width
            self.height = height
            self._update_grids()

    def generate(self):
        """Generate the interference pattern based on current parameters."""
        # Shift coordinates based on center position
        cx = (self.center_x - 0.5) * 2
        cy = (self.center_y - 0.5) * 2
        X_shifted = self.X - cx
        Y_shifted = self.Y - cy

        # Calculate radial distance from center
        R = np.sqrt(X_shifted**2 + Y_shifted**2)

        # Calculate spatial frequency (cycles per unit)
        k = (2 * np.pi * self.width) / (self.fringe_spacing * 2)

        # Generate pattern based on type
        if self.pattern_type == 'circular':
            phase_pattern = self._generate_circular(k, R, X_shifted, Y_shifted)
        elif self.pattern_type == 'linear':
            phase_pattern = self._generate_linear(k, R, X_shifted, Y_shifted)
        elif self.pattern_type == 'newton_rings':
            phase_pattern = self._generate_newton_rings(k, R, X_shifted, Y_shifted)
        else:
            phase_pattern = k * R + self.phase

        # Generate interference pattern (cosine gives bright center)
        fringes = np.cos(phase_pattern)

        # Apply contrast
        fringes = fringes * self.contrast

        # Normalize to 0-1 range
        pattern = (fringes + 1) / 2

        # Apply Gaussian beam envelope
        if self.beam_width > 0:
            sigma = self.beam_width
            envelope = np.exp(-(X_shifted**2 + Y_shifted**2) / (2 * sigma**2))
            pattern = pattern * envelope + 0.05 * (1 - envelope)

        # Add noise
        if self.noise_level > 0:
            noise = np.random.normal(0, self.noise_level * 0.2, pattern.shape)
            pattern = np.clip(pattern + noise, 0, 1)

        # Convert to 8-bit grayscale
        return (pattern * 255).astype(np.uint8)

    def _generate_circular(self, k, R, X_shifted, Y_shifted):
        """Generate circular interference fringes."""
        phase_pattern = k * R + self.phase
        # Add tilt (simulates mirror misalignment)
        phase_pattern += self.tilt_x * k * X_shifted * 0.5
        phase_pattern += self.tilt_y * k * Y_shifted * 0.5
        # Add defocus (quadratic phase - changes fringe spacing radially)
        phase_pattern += self.defocus * k * R**2 * 2.0
        return phase_pattern

    def _generate_linear(self, k, R, X_shifted, Y_shifted):
        """Generate linear interference fringes (typical Michelson output)."""
        # Tilt controls the fringe angle and density
        tilt_mag = np.sqrt(self.tilt_x**2 + self.tilt_y**2) + 0.3
        angle = np.arctan2(self.tilt_y, self.tilt_x + 0.001)
        phase_pattern = k * tilt_mag * (X_shifted * np.cos(angle) + Y_shifted * np.sin(angle))
        phase_pattern += self.phase
        # Defocus adds wavefront curvature (fringes curve at edges)
        phase_pattern += self.defocus * k * R**2 * 1.5
        return phase_pattern

    def _generate_newton_rings(self, k, R, X_shifted, Y_shifted):
        """Generate Newton's rings pattern."""
        phase_pattern = k * R**2 * 0.5 + self.phase
        phase_pattern += self.tilt_x * k * X_shifted * 0.3
        phase_pattern += self.tilt_y * k * Y_shifted * 0.3
        return phase_pattern

    def get_line(self, frame, position=0.5, orientation='horizontal'):
        """Extract a line from the pattern for FFT analysis."""
        if orientation == 'horizontal':
            row = int(position * frame.shape[0])
            row = np.clip(row, 0, frame.shape[0] - 1)
            return frame[row, :]
        else:
            col = int(position * frame.shape[1])
            col = np.clip(col, 0, frame.shape[1] - 1)
            return frame[:, col]

    def get_parameters(self):
        """Return current parameters as a dictionary."""
        return {
            'pattern_type': self.pattern_type,
            'fringe_spacing': self.fringe_spacing,
            'contrast': self.contrast,
            'center_x': self.center_x,
            'center_y': self.center_y,
            'phase': self.phase,
            'tilt_x': self.tilt_x,
            'tilt_y': self.tilt_y,
            'beam_width': self.beam_width,
            'noise_level': self.noise_level,
            'defocus': self.defocus
        }

    def set_parameters(self, params):
        """Set parameters from a dictionary."""
        for key, value in params.items():
            if hasattr(self, key):
                setattr(self, key, value)
