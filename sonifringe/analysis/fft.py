"""
FFT Analysis Module
Extracts spatial frequency content from interference patterns.
"""

import numpy as np
from scipy import signal
from ..config import FFT_SIZE, WINDOW_TYPE


class FFTAnalyzer:
    """Performs FFT analysis on line profiles from interference patterns."""

    def __init__(self, fft_size=FFT_SIZE, window_type=WINDOW_TYPE):
        self.fft_size = fft_size
        self.window_type = window_type
        self._window = self._create_window(fft_size, window_type)
        self._prev_magnitudes = None

        # Smoothed values for stability
        self._smoothed_spacing = 30.0
        self._smoothed_contrast = 0.5
        self.spacing_responsiveness = 0.4  # Higher = faster response (0.1-0.8)

        # Cached interpolation indices for performance
        self._interp_indices = None
        self._last_input_size = None

        # Pre-computed blur kernel for fringe spacing measurement
        self._blur_kernel = np.ones(5) / 5

    def _create_window(self, size, window_type):
        """Create a window function to reduce spectral leakage."""
        if window_type == 'hann':
            return np.hanning(size)
        elif window_type == 'blackman':
            return np.blackman(size)
        elif window_type == 'hamming':
            return np.hamming(size)
        else:
            return np.ones(size)

    def analyze(self, line_data):
        """
        Perform FFT analysis on a line profile.

        Args:
            line_data: 1D numpy array of intensity values

        Returns:
            dict containing:
                - magnitudes: FFT magnitude spectrum (positive frequencies only)
                - phases: FFT phase spectrum
                - frequencies: Normalized frequency bins (0 to 0.5)
                - dominant_freq: Index of the dominant frequency bin
                - spectral_centroid: Weighted average frequency
        """
        # Resample to FFT size if needed (with cached indices for performance)
        if len(line_data) != self.fft_size:
            if self._last_input_size != len(line_data):
                self._interp_indices = np.linspace(0, len(line_data) - 1, self.fft_size)
                self._last_input_size = len(line_data)
            line_data = np.interp(
                self._interp_indices,
                np.arange(len(line_data)),
                line_data
            )

        # Convert to float and normalize
        data = line_data.astype(float)
        data = (data - data.mean()) / (data.std() + 1e-10)

        # Apply window
        windowed = data * self._window

        # FFT (rfft for real input - returns only positive frequencies)
        spectrum = np.fft.rfft(windowed)
        magnitudes = np.abs(spectrum)
        phases = np.angle(spectrum)

        # Remove DC component
        magnitudes[0] = 0

        # Normalize magnitudes
        max_mag = magnitudes.max()
        if max_mag > 0:
            magnitudes_norm = magnitudes / max_mag
        else:
            magnitudes_norm = magnitudes

        # Calculate frequency bins (normalized 0 to 0.5)
        frequencies = np.fft.rfftfreq(self.fft_size)

        # Find dominant frequency (excluding DC, with bounds check)
        if len(magnitudes) > 2:
            dominant_idx = np.argmax(magnitudes[1:]) + 1
        else:
            dominant_idx = 0

        # Calculate spectral centroid (with epsilon for numerical stability)
        mag_sum = magnitudes.sum()
        if mag_sum > 1e-10:
            centroid = np.sum(frequencies * magnitudes) / mag_sum
        else:
            centroid = 0

        # Store for temporal analysis
        self._prev_magnitudes = magnitudes_norm.copy()

        # Measure fringe spacing and contrast from original line data
        fringe_spacing = self.measure_fringe_spacing(line_data)
        contrast = self.measure_contrast(line_data)

        return {
            'magnitudes': magnitudes_norm,
            'magnitudes_raw': magnitudes,
            'phases': phases,
            'frequencies': frequencies,
            'dominant_freq': dominant_idx,
            'dominant_freq_norm': frequencies[dominant_idx],
            'spectral_centroid': centroid,
            'num_bins': len(magnitudes),
            # New intuitive measurements
            'fringe_spacing': fringe_spacing,  # In pixels
            'contrast': contrast,  # 0-1 visibility
        }

    def get_bin_frequencies(self, sample_rate=1.0):
        """
        Get the actual frequencies for each FFT bin.

        Args:
            sample_rate: Spatial sampling rate (pixels per unit)

        Returns:
            Array of frequencies in cycles per unit
        """
        return np.fft.rfftfreq(self.fft_size, d=1.0/sample_rate)

    def set_fft_size(self, size):
        """Update FFT size."""
        if size != self.fft_size:
            self.fft_size = size
            self._window = self._create_window(size, self.window_type)
            self._prev_magnitudes = None
            # Reset cached interpolation indices
            self._interp_indices = None
            self._last_input_size = None

    def set_window_type(self, window_type):
        """Update window function type."""
        if window_type != self.window_type:
            self.window_type = window_type
            self._window = self._create_window(self.fft_size, window_type)

    def measure_fringe_spacing(self, line_data):
        """
        Measure fringe spacing directly from peak detection.

        Args:
            line_data: 1D numpy array of intensity values

        Returns:
            Average fringe spacing in pixels (smoothed for stability)
        """
        line = line_data.astype(float)

        # Smooth slightly to reduce noise (using pre-computed kernel)
        if len(line) > 10:
            line = np.convolve(line, self._blur_kernel, mode='same')

        # Find peaks (local maxima)
        peaks, _ = signal.find_peaks(line, distance=5, prominence=10)

        if len(peaks) >= 2:
            # Calculate average spacing between consecutive peaks
            spacings = np.diff(peaks)
            avg_spacing = np.mean(spacings)

            # Smooth the measurement (responsiveness controls speed)
            self._smoothed_spacing += (avg_spacing - self._smoothed_spacing) * self.spacing_responsiveness
        else:
            # Fallback: use FFT dominant frequency
            if len(line_data) > 0:
                # Quick FFT to get dominant frequency
                spectrum = np.abs(np.fft.rfft(line - line.mean()))
                spectrum[0] = 0  # Remove DC
                if spectrum.max() > 0:
                    dom_idx = np.argmax(spectrum[1:]) + 1
                    if dom_idx > 0:
                        # Convert frequency bin to spacing
                        spacing = len(line_data) / dom_idx
                        self._smoothed_spacing += (spacing - self._smoothed_spacing) * self.spacing_responsiveness

        return self._smoothed_spacing

    def measure_contrast(self, line_data):
        """
        Measure fringe contrast (visibility).

        High contrast = clear fringes, low contrast = washed out.

        Args:
            line_data: 1D numpy array of intensity values

        Returns:
            Contrast value 0-1 (smoothed for stability)
        """
        line = line_data.astype(float)

        if len(line) < 2:
            return self._smoothed_contrast

        # Michelson contrast: (max - min) / (max + min)
        i_max = np.percentile(line, 95)  # Use percentiles to reduce noise sensitivity
        i_min = np.percentile(line, 5)

        if (i_max + i_min) > 0:
            contrast = (i_max - i_min) / (i_max + i_min)
        else:
            contrast = 0

        # Smooth for stability
        self._smoothed_contrast += (contrast - self._smoothed_contrast) * 0.15

        return self._smoothed_contrast
