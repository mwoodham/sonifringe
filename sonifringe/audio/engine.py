"""
Audio Engine
Core audio output handling with low-latency callback.
"""

import numpy as np
import sounddevice as sd
from threading import Lock
from ..config import SAMPLE_RATE, BLOCK_SIZE, NUM_CHANNELS
from ..analysis.features import FeatureBus, features_to_legacy
from .effects import EffectsChain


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

        # Thread-safe data sharing: analysis features live on the feature bus.
        # Analyzers publish namespaced features (video thread); the audio
        # callback reads a cheap snapshot (see analysis/features.py).
        self.feature_bus = FeatureBus()

        # Master output
        self.master_volume = 0.8
        self._prev_master_volume = 0.8  # For smoothing
        self._limiter_threshold = 0.95
        self._limiter_attack = 0.001
        self._limiter_release = 0.1
        self._limiter_gain = 1.0

        # Signal gate - mutes output when input contrast is too low (black/dark input)
        self.signal_gate_threshold = 0.03  # Contrast below this = gate closed
        self._gate_gain = 0.0  # Current gate gain (smoothed)

        # Fringe-presence gate - mutes output when there aren't real fringes.
        # Direct sonification: no fringes detected => no sound. A single peak (or
        # zero) is not an interference pattern, so the gate stays closed below this.
        self.fringe_gate_enabled = True
        self.min_fringe_peaks = 2

        # Fringe-confidence -> loudness. When enabled, the gate opens *proportionally*
        # to fringe clarity instead of fully on/off: faint fringes are quiet, strong
        # clear fringes are full volume. Contrast at/above confidence_full = full level.
        self.confidence_to_level = True
        self.confidence_full = 0.6  # contrast that maps to full output

        # Gate envelope: how fast the gain ramps toward its target. Stored as
        # per-buffer one-pole coefficients; defaults preserve the original feel
        # (~0.85s open, ~0.14s close). Exposed so a fast attack lets brief fringe
        # pulses snap up to full volume instead of fading in too slowly.
        self.gate_attack_coef = 0.05   # open (rising) speed
        self.gate_release_coef = 0.30  # close (falling) speed

        # Stale-feature gate (default OFF - a behavior change when enabled).
        # When on, the gate closes if the newest published features are older
        # than the threshold: dead camera / stalled analysis => silence
        # instead of a frozen drone. Uses 'meta.time' (time.monotonic()) that
        # the analysis pipeline publishes with every feature set.
        self.stale_gate_enabled = False
        self.stale_gate_threshold = 0.5  # seconds

        # Global effects chain
        self.effects = EffectsChain(sample_rate)

        # Performance monitoring
        self.peak_level = 0.0
        self.callback_time = 0.0  # Time spent in callback (ms)
        self.buffer_time = 0.0   # Time available per buffer (ms)
        self.cpu_load = 0.0      # callback_time / buffer_time
        self.underrun_count = 0  # Number of buffer underruns
        self.status_messages = []  # Recent status messages

        # Oscilloscope buffer (for visualization)
        self._scope_buffer_size = 512
        self._scope_buffer = np.zeros(self._scope_buffer_size, dtype=np.float32)
        self._scope_lock = Lock()

    def publish_features(self, features):
        """Publish analyzer features to the bus (called from video thread).

        Arrays are copied at publish time by the bus, so the audio-side
        snapshot stays copy-free.
        """
        self.feature_bus.publish(features)

    def get_features(self):
        """Get the raw feature snapshot (for feature-aware consumers)."""
        return self.feature_bus.snapshot()

    def set_fft_data(self, fft_result):
        """Compat shim: publish an FFTAnalyzer result dict to the feature bus.

        Args:
            fft_result: Full FFT analysis result dict containing:
                - magnitudes: FFT magnitude spectrum
                - phases: FFT phase spectrum
                - fringe_spacing: Measured fringe spacing in pixels
                - contrast: Fringe visibility (0-1)
                - dominant_freq, spectral_centroid, etc.
        """
        phases = fft_result.get('phases')
        self.feature_bus.publish({
            'fft.magnitudes': fft_result['magnitudes'],
            'fft.phases': phases if phases is not None else None,
            'fringe.spacing': fft_result.get('fringe_spacing', 30.0),
            'fringe.contrast': fft_result.get('contrast', 0.5),
            'fringe.num_peaks': len(fft_result.get('fringe_peaks', [])),
            'fft.dominant_bin': fft_result.get('dominant_freq', 0),
            'fft.dominant_freq_norm': fft_result.get('dominant_freq_norm', 0.1),
            'fft.spectral_centroid': fft_result.get('spectral_centroid', 0.0),
        })

    def set_line_data(self, line):
        """Compat shim: publish the raw line profile to the feature bus."""
        self.feature_bus.publish({'line.profile': line})

    def set_motion_data(self, motion):
        """Compat shim: publish the motion amount to the feature bus."""
        self.feature_bus.publish({'motion.amount': float(motion)})

    def get_data(self):
        """Get current data in the legacy {'fft','line','motion'} shape
        (called from audio thread; keeps the mixer and gates unchanged)."""
        return features_to_legacy(self.feature_bus.snapshot())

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

        # Get latest data (one snapshot feeds both the legacy-shaped mixer
        # dict and the staleness metadata check below)
        features = self.feature_bus.snapshot()
        data = features_to_legacy(features)

        # Generate audio from each synth
        output = np.zeros(frames, dtype=np.float32)

        if self.mixer and data['fft'] is not None:
            # Get mixed output from all synths
            output = self.mixer.process(data, frames, self.sample_rate)

        # Apply signal gate. Two conditions must hold for the gate to open:
        #   1. Contrast above the brightness floor (rejects black/dark frames).
        #   2. Enough fringe peaks to be a real interference pattern (rejects
        #      flat, fringe-less fields that would otherwise still make sound).
        # This keeps the sonification honest: no fringes => silence.
        fft = data['fft']
        contrast = fft.get('contrast', 0.5) if fft else 0.5
        num_peaks = fft.get('num_peaks', self.min_fringe_peaks) if fft else self.min_fringe_peaks
        has_signal = contrast >= self.signal_gate_threshold
        has_fringes = (not self.fringe_gate_enabled) or num_peaks >= self.min_fringe_peaks
        # Optional stale-feature gate (default off; see __init__).
        is_stale = False
        if self.stale_gate_enabled:
            feature_time = features.get('meta.time')
            is_stale = (feature_time is None or
                        (time_module.monotonic() - feature_time) > self.stale_gate_threshold)
        if not (has_signal and has_fringes) or is_stale:
            target_gate = 0.0
        elif self.confidence_to_level:
            # Scale volume with fringe clarity (contrast). Faint = quiet, clear = full.
            target_gate = float(np.clip(contrast / self.confidence_full, 0.0, 1.0))
        else:
            target_gate = 1.0
        # Smooth gate transitions with adjustable attack (open) / release (close).
        prev_gain = self._gate_gain
        if target_gate < self._gate_gain:
            self._gate_gain += (target_gate - self._gate_gain) * self.gate_release_coef
        else:
            self._gate_gain += (target_gate - self._gate_gain) * self.gate_attack_coef
        # Apply the gate as a per-sample ramp (prev -> new) rather than one scalar for
        # the whole buffer. A per-buffer scalar steps the amplitude every buffer during
        # any fade/pulse -> zipper crackle (heard as a click when audio comes in/out).
        # Ramping makes the volume envelope continuous, like the master volume below.
        if prev_gain < 0.0005 and self._gate_gain < 0.0005:
            output[:] = 0.0  # fully closed - stay silent
        else:
            output *= np.linspace(prev_gain, self._gate_gain, frames, dtype=np.float32)

        # Apply global effects (chorus, delay, reverb)
        output = self.effects.process(output)

        # Apply master volume with smoothing (prevents zipper noise)
        if self._prev_master_volume != self.master_volume:
            ramp = np.linspace(self._prev_master_volume, self.master_volume, frames, dtype=np.float32)
            output *= ramp
            self._prev_master_volume = self.master_volume
        else:
            output *= self.master_volume

        # Soft limiter
        output = self._apply_limiter(output)

        # Update peak level for metering
        self.peak_level = max(self.peak_level * 0.95, np.abs(output).max())

        # Update oscilloscope buffer (downsample to fit)
        with self._scope_lock:
            if len(output) >= self._scope_buffer_size:
                # Downsample to buffer size
                indices = np.linspace(0, len(output) - 1, self._scope_buffer_size).astype(int)
                self._scope_buffer[:] = output[indices]
            else:
                # Just copy what we have
                self._scope_buffer[:len(output)] = output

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

    def set_fringe_gate_enabled(self, enabled):
        """Enable/disable the fringe-presence gate (no fringes => silence)."""
        self.fringe_gate_enabled = bool(enabled)

    def set_min_fringe_peaks(self, value):
        """Set minimum fringe peaks required for the gate to open (>= 2)."""
        self.min_fringe_peaks = int(max(2, value))

    def set_confidence_to_level(self, enabled):
        """Enable/disable proportional loudness from fringe clarity (contrast)."""
        self.confidence_to_level = bool(enabled)

    def set_stale_gate_enabled(self, enabled):
        """Enable/disable the stale-feature gate (default off).

        When enabled, output is muted if the analysis pipeline hasn't
        published features within the threshold - installation-mode
        insurance: dead camera => silence, not a frozen drone.
        """
        self.stale_gate_enabled = bool(enabled)

    def set_stale_gate_threshold(self, seconds):
        """Set the feature-age threshold (seconds) for the stale gate."""
        self.stale_gate_threshold = max(0.05, float(seconds))

    def set_gate_sensitivity(self, value):
        """Set how easily contrast reaches full volume (0-1).

        Higher = more sensitive: full volume at fainter fringes (louder overall).
        Maps to the contrast value that yields full output (confidence_full):
        value 0 -> needs ~full contrast (1.0); value 1 -> full at low contrast (0.1).
        """
        value = float(np.clip(value, 0.0, 1.0))
        self.confidence_full = 0.1 + (1.0 - value) * 0.9

    def _ms_to_coef(self, ms):
        """Convert a one-pole time constant (ms) to a per-buffer coefficient."""
        buffer_rate = self.sample_rate / self.block_size  # buffers per second
        tau = max(float(ms), 1.0) / 1000.0  # seconds
        coef = 1.0 - np.exp(-1.0 / max(tau * buffer_rate, 1e-6))
        return float(np.clip(coef, 0.001, 1.0))

    def set_gate_attack_ms(self, ms):
        """Set gate open (attack) time in ms. Lower = pulses snap up faster/louder."""
        self.gate_attack_coef = self._ms_to_coef(ms)

    def set_gate_release_ms(self, ms):
        """Set gate close (release) time in ms. Lower = tighter, snappier gating."""
        self.gate_release_coef = self._ms_to_coef(ms)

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

    def get_recent_samples(self):
        """Get recent audio samples for oscilloscope display."""
        with self._scope_lock:
            return self._scope_buffer.copy()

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
