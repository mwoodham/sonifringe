"""
Audio Engine
Core audio output handling with low-latency callback.
"""

import numpy as np
import sounddevice as sd
from threading import Lock
from ..config import SAMPLE_RATE, BLOCK_SIZE, NUM_CHANNELS


class AudioEngine:
    """
    Main audio engine handling real-time audio output.
    Uses a callback-based approach for low latency.
    """

    def __init__(self, sample_rate=SAMPLE_RATE, block_size=BLOCK_SIZE):
        self.sample_rate = sample_rate
        self.block_size = block_size
        self.running = False
        self.stream = None

        # Synthesis modules (set externally)
        self.synths = []  # List of synth objects with generate() method
        self.mixer = None  # Mixer object

        # Thread-safe data sharing
        self._lock = Lock()
        self._fft_data = None
        self._line_data = None
        self._motion_data = 0.0

        # Master output
        self.master_volume = 0.8
        self._limiter_threshold = 0.95
        self._limiter_attack = 0.001
        self._limiter_release = 0.1
        self._limiter_gain = 1.0

        # Performance monitoring
        self.peak_level = 0.0
        self.callback_time = 0.0  # Time spent in callback (ms)
        self.buffer_time = 0.0   # Time available per buffer (ms)
        self.cpu_load = 0.0      # callback_time / buffer_time
        self.underrun_count = 0  # Number of buffer underruns
        self.status_messages = []  # Recent status messages

    def set_fft_data(self, fft_result):
        """Update FFT data (called from video thread).

        Args:
            fft_result: Full FFT analysis result dict containing:
                - magnitudes: FFT magnitude spectrum
                - phases: FFT phase spectrum
                - fringe_spacing: Measured fringe spacing in pixels
                - contrast: Fringe visibility (0-1)
                - dominant_freq, spectral_centroid, etc.
        """
        with self._lock:
            # Deep copy the dict and its arrays
            self._fft_data = {
                'magnitudes': fft_result['magnitudes'].copy(),
                'phases': fft_result['phases'].copy() if fft_result.get('phases') is not None else None,
                'fringe_spacing': fft_result.get('fringe_spacing', 30.0),
                'contrast': fft_result.get('contrast', 0.5),
                'dominant_freq': fft_result.get('dominant_freq', 0),
                'dominant_freq_norm': fft_result.get('dominant_freq_norm', 0.1),
                'spectral_centroid': fft_result.get('spectral_centroid', 0.0),
            }

    def set_line_data(self, line):
        """Update raw line data (called from video thread)."""
        with self._lock:
            self._line_data = line.copy()

    def set_motion_data(self, motion):
        """Update motion amount (called from video thread)."""
        with self._lock:
            self._motion_data = float(motion)

    def get_data(self):
        """Get current data (called from audio thread)."""
        with self._lock:
            return {
                'fft': self._fft_data,
                'line': self._line_data,
                'motion': self._motion_data
            }

    def _audio_callback(self, outdata, frames, time, status):
        """Audio callback - runs in high-priority thread."""
        import time as time_module
        callback_start = time_module.perf_counter()

        # Track buffer underruns
        if status:
            self.status_messages.append(str(status))
            if len(self.status_messages) > 10:
                self.status_messages.pop(0)
            if 'underflow' in str(status).lower():
                self.underrun_count += 1

        # Get latest data
        data = self.get_data()

        # Generate audio from each synth
        output = np.zeros(frames, dtype=np.float32)

        if self.mixer and data['fft'] is not None:
            # Get mixed output from all synths
            output = self.mixer.process(data, frames, self.sample_rate)

        # Apply master volume
        output *= self.master_volume

        # Soft limiter
        output = self._apply_limiter(output)

        # Update peak level for metering
        self.peak_level = max(self.peak_level * 0.95, np.abs(output).max())

        # Output (mono to all channels)
        outdata[:] = output.reshape(-1, 1)

        # Performance metrics
        callback_end = time_module.perf_counter()
        self.callback_time = (callback_end - callback_start) * 1000  # ms
        self.buffer_time = (frames / self.sample_rate) * 1000  # ms
        self.cpu_load = self.callback_time / self.buffer_time if self.buffer_time > 0 else 0

    def _apply_limiter(self, audio):
        """Apply soft limiting to prevent clipping."""
        # Simple soft clipper with tanh
        threshold = self._limiter_threshold
        audio = np.where(
            np.abs(audio) > threshold,
            threshold * np.tanh(audio / threshold),
            audio
        )
        return np.clip(audio, -1.0, 1.0)

    def start(self):
        """Start the audio stream."""
        if self.running:
            return

        # Ensure any previous stream is fully cleaned up
        self._cleanup_stream()

        try:
            self.stream = sd.OutputStream(
                samplerate=self.sample_rate,
                blocksize=self.block_size,
                channels=NUM_CHANNELS,
                dtype=np.float32,
                callback=self._audio_callback,
                latency=0.05  # 50ms latency for stability (was 'low')
            )
            self.stream.start()
            self.running = True
            print(f"Audio started: {self.sample_rate}Hz, {self.block_size} samples")
        except Exception as e:
            print(f"Failed to start audio: {e}")
            self._cleanup_stream()

    def _cleanup_stream(self):
        """Properly cleanup audio stream resources."""
        import time
        self.running = False
        if self.stream is not None:
            try:
                if self.stream.active:
                    self.stream.stop()
                self.stream.close()
            except Exception:
                pass
            self.stream = None
            # Give macOS CoreAudio time to release resources
            time.sleep(0.1)

    def stop(self):
        """Stop the audio stream."""
        self._cleanup_stream()
        print("Audio stopped")

    def set_master_volume(self, volume):
        """Set master volume (0-1)."""
        self.master_volume = np.clip(volume, 0.0, 1.0)

    def get_peak_level(self):
        """Get current peak level for metering."""
        level = self.peak_level
        self.peak_level *= 0.9  # Decay
        return level

    def get_audio_stats(self):
        """Get audio performance statistics."""
        return {
            'callback_time_ms': self.callback_time,
            'buffer_time_ms': self.buffer_time,
            'cpu_load': self.cpu_load,
            'underrun_count': self.underrun_count,
            'status_messages': list(self.status_messages),
            'sample_rate': self.sample_rate,
            'block_size': self.block_size,
        }

    def reset_stats(self):
        """Reset performance statistics."""
        self.underrun_count = 0
        self.status_messages.clear()

    def list_devices(self):
        """List available audio devices."""
        return sd.query_devices()

    def set_device(self, device_id):
        """Set output device."""
        was_running = self.running
        if was_running:
            self.stop()
        sd.default.device[1] = device_id
        if was_running:
            self.start()
