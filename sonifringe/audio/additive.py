"""
Additive Synthesis
FFT bins mapped to oscillator bank - the physics-direct approach.
"""

import numpy as np
from ..config import MIN_AUDIO_FREQ, MAX_AUDIO_FREQ, NUM_OSCILLATORS, AMPLITUDE_SMOOTHING


class AdditiveSynth:
    """
    Additive synthesizer that maps FFT magnitudes to sine oscillators.
    Each spatial frequency bin becomes an audio oscillator.
    """

    def __init__(self, num_oscillators=NUM_OSCILLATORS, sample_rate=48000):
        self.num_oscillators = num_oscillators
        self.sample_rate = sample_rate

        # Frequency range
        self.min_freq = MIN_AUDIO_FREQ
        self.max_freq = MAX_AUDIO_FREQ
        self._target_min_freq = MIN_AUDIO_FREQ
        self._target_max_freq = MAX_AUDIO_FREQ

        # Oscillator state
        self.phases = np.zeros(num_oscillators)
        self.frequencies = self._calculate_frequencies()
        self._target_frequencies = self.frequencies.copy()
        self.amplitudes = np.zeros(num_oscillators)
        self.target_amplitudes = np.zeros(num_oscillators)

        # Smoothing for amplitude changes (prevents clicks)
        self.smoothing = AMPLITUDE_SMOOTHING
        self.amplitude_threshold = 0.01

        # Harmonic mode: lock frequencies to harmonic series
        self.harmonic_mode = False
        self.fundamental = 110.0  # A2

        # Brightness control - attenuate high frequencies
        self.brightness = 1.0  # 0-1
        self._target_brightness = 1.0

        # NEW: Spread/detune for chorus effect
        self.spread = 0.0  # 0-1, amount of random detuning
        self._target_spread = 0.0
        self._detune_offsets = np.random.uniform(-1, 1, num_oscillators)

        # NEW: Waveform type
        self.waveform = 'sine'  # 'sine', 'triangle', 'saw', 'square'

        # NEW: Spectral tilt (different brightness curves)
        self.tilt = 0.0  # -1 = boost lows, 0 = neutral, +1 = boost highs
        self._target_tilt = 0.0

        # Parameter smoothing rate (for smooth preset transitions)
        self._param_smoothing = 0.02

        # NEW: Sub-oscillator for warmth/body
        self.sub_level = 0.0  # 0-1, mix level of sub
        self._target_sub_level = 0.0
        self.sub_octave = -1  # -1 = one octave below, -2 = two octaves below
        self.sub_phase = 0.0

        # NEW: Intuitive mapping options
        self.pitch_follows_spacing = False  # When True, fringe spacing controls pitch
        # On by default: clear fringes = bright sound, washed-out = muffled. This ties
        # timbre directly to fringe visibility without changing additive's spectral
        # character (unlike pitch_follows_spacing, which forces harmonic mode).
        self.contrast_to_brightness = True  # When True, fringe contrast controls brightness
        # Spacing -> timbre (NOT pitch): narrow fringes = bright, wide = dark. This
        # lets you "hear the spacing" as a brightness sweep while pitch stays stable.
        # Takes precedence over contrast_to_brightness when both are on (it owns
        # brightness, leaving contrast free to drive loudness in the engine).
        self.spacing_to_brightness = False

        # Spacing-to-pitch mapping parameters
        self._spacing_min = 10.0   # Narrow fringes (pixels) → high pitch
        self._spacing_max = 150.0  # Wide fringes (pixels) → low pitch
        self._pitch_min = 55.0     # Hz (A1) for wide fringes
        self._pitch_max = 440.0    # Hz (A4) for narrow fringes

    def _calculate_frequencies(self):
        """Calculate oscillator frequencies (logarithmic spacing)."""
        # Log spacing sounds more natural
        # Use target values to avoid issues with mid-interpolation values
        return np.logspace(
            np.log10(self._target_min_freq),
            np.log10(self._target_max_freq),
            self.num_oscillators
        )

    def set_frequency_range(self, min_freq, max_freq):
        """Update frequency range (smoothed)."""
        self._target_min_freq = min_freq
        self._target_max_freq = max_freq
        # Calculate target frequencies for smooth interpolation
        self._target_frequencies = np.logspace(
            np.log10(min_freq),
            np.log10(max_freq),
            self.num_oscillators
        )

    def set_harmonic_mode(self, enabled, fundamental=110.0):
        """Enable harmonic mode - lock to harmonic series."""
        self.harmonic_mode = bool(enabled)  # Ensure boolean type
        self.fundamental = fundamental
        if self.harmonic_mode:
            # Set target frequencies to harmonics (smoothed)
            self._target_frequencies = np.array([
                fundamental * (i + 1)
                for i in range(self.num_oscillators)
            ])
        else:
            self._target_frequencies = self._calculate_frequencies()

    def update(self, fft_data):
        """Update target amplitudes from FFT data."""
        if fft_data is None or 'magnitudes' not in fft_data:
            return

        magnitudes = fft_data['magnitudes']

        # Resample magnitudes to match oscillator count
        if len(magnitudes) != self.num_oscillators:
            # Use linear interpolation
            indices = np.linspace(0, len(magnitudes) - 1, self.num_oscillators)
            magnitudes = np.interp(indices, np.arange(len(magnitudes)), magnitudes)

        # Note: brightness and tilt are applied in generate() for immediate effect
        self.target_amplitudes = magnitudes

        # Intuitive mapping: pitch follows fringe spacing
        if self.pitch_follows_spacing and 'fringe_spacing' in fft_data:
            spacing = fft_data['fringe_spacing']
            self._update_pitch_from_spacing(spacing)

        # Intuitive mapping: contrast controls brightness
        if self.contrast_to_brightness and 'contrast' in fft_data:
            contrast = fft_data['contrast']
            # Map contrast (0-1) to brightness (0.2-1.0) - never fully silent
            self._target_brightness = 0.2 + contrast * 0.8

        # Intuitive mapping: spacing controls brightness (pitch stays stable).
        # Applied after contrast so it wins when both are enabled.
        if self.spacing_to_brightness and 'fringe_spacing' in fft_data:
            self._update_brightness_from_spacing(fft_data['fringe_spacing'])

    def _update_pitch_from_spacing(self, spacing_pixels):
        """
        Update pitch based on fringe spacing.
        Narrow fringes = high pitch, wide fringes = low pitch.
        """
        # Clamp spacing to expected range
        spacing = np.clip(spacing_pixels, self._spacing_min, self._spacing_max)

        # Logarithmic mapping: spacing → pitch (inverse relationship)
        # log(spacing) maps to log(pitch) inversely
        log_spacing = np.log(spacing)
        log_spacing_min = np.log(self._spacing_min)
        log_spacing_max = np.log(self._spacing_max)

        # Normalize to 0-1 (inverted: small spacing = 1, large spacing = 0)
        t = 1.0 - (log_spacing - log_spacing_min) / (log_spacing_max - log_spacing_min)

        # Map to pitch range (logarithmic)
        log_pitch_min = np.log(self._pitch_min)
        log_pitch_max = np.log(self._pitch_max)
        pitch = np.exp(log_pitch_min + t * (log_pitch_max - log_pitch_min))

        # Update fundamental for harmonic mode
        self.fundamental = pitch
        if self.harmonic_mode or self.pitch_follows_spacing:
            self._target_frequencies = np.array([
                pitch * (i + 1) for i in range(self.num_oscillators)
            ])

    def _update_brightness_from_spacing(self, spacing_pixels):
        """
        Map fringe spacing to brightness (timbre, not pitch).
        Narrow fringes = bright, wide fringes = dark. Uses the same log spacing
        range as the pitch mapping so it tracks consistently.
        """
        spacing = np.clip(spacing_pixels, self._spacing_min, self._spacing_max)
        log_spacing = np.log(spacing)
        log_min = np.log(self._spacing_min)
        log_max = np.log(self._spacing_max)
        # Inverted: narrow spacing -> 1 (bright), wide spacing -> 0 (dark)
        t = 1.0 - (log_spacing - log_min) / (log_max - log_min)
        # Keep a floor so wide fringes are dark but not fully muffled
        self._target_brightness = 0.3 + t * 0.7

    def set_spacing_to_brightness(self, enabled):
        """Enable/disable spacing-to-brightness mapping (narrow=bright, wide=dark)."""
        self.spacing_to_brightness = bool(enabled)

    def set_pitch_follows_spacing(self, enabled):
        """Enable/disable pitch-follows-spacing mode."""
        self.pitch_follows_spacing = bool(enabled)
        if enabled:
            # Enable harmonic mode for cleaner pitch tracking
            self.harmonic_mode = True
        else:
            # Don't automatically disable harmonic_mode - it's an independent setting
            # Only recalculate frequencies if harmonic mode is also off
            if not self.harmonic_mode:
                self._target_frequencies = self._calculate_frequencies()

    def set_pitch_range(self, pitch_min, pitch_max):
        """Set the pitch range for spacing-to-pitch mapping."""
        self._pitch_min = max(20.0, float(pitch_min))
        self._pitch_max = min(2000.0, float(pitch_max))
        # Ensure min < max
        if self._pitch_min >= self._pitch_max:
            self._pitch_max = self._pitch_min + 50.0

    def set_contrast_to_brightness(self, enabled):
        """Enable/disable contrast-to-brightness mapping."""
        self.contrast_to_brightness = bool(enabled)

    def _generate_waveform(self, phases):
        """Generate waveform samples based on waveform type."""
        if self.waveform == 'sine':
            return np.sin(phases)
        elif self.waveform == 'triangle':
            # Triangle wave from phase
            return 2.0 * np.abs(2.0 * (phases / (2 * np.pi) % 1.0) - 1.0) - 1.0
        elif self.waveform == 'saw':
            return 2.0 * (phases / (2 * np.pi) % 1.0) - 1.0
        elif self.waveform == 'square':
            return np.sign(np.sin(phases))
        return np.sin(phases)

    def generate(self, num_samples):
        """Generate audio samples."""
        output = np.zeros(num_samples, dtype=np.float32)

        # Smooth parameter transitions (per-buffer, fixed coefficient)
        # 0.1 gives smooth ~500ms transitions
        param_smooth = 0.1
        self.brightness += (self._target_brightness - self.brightness) * param_smooth
        self.tilt += (self._target_tilt - self.tilt) * param_smooth
        self.spread += (self._target_spread - self.spread) * param_smooth
        self.sub_level += (self._target_sub_level - self.sub_level) * param_smooth

        # Smooth frequency transitions (prevents stepping when moving sliders fast)
        # Use a fixed per-buffer coefficient, NOT scaled by num_samples
        # 0.3 gives faster response for pitch tracking (~300ms to 90%)
        freq_smooth = 0.3 if self.pitch_follows_spacing else 0.15
        self.frequencies += (self._target_frequencies - self.frequencies) * freq_smooth
        self.min_freq += (self._target_min_freq - self.min_freq) * freq_smooth
        self.max_freq += (self._target_max_freq - self.max_freq) * freq_smooth

        # Smooth amplitude transitions
        self.amplitudes += (self.target_amplitudes - self.amplitudes) * self.smoothing

        # Only compute oscillators above threshold
        active_mask = self.amplitudes > self.amplitude_threshold
        if not np.any(active_mask):
            return output

        # Vectorized oscillator generation
        active_indices = np.where(active_mask)[0]
        active_freqs = self.frequencies[active_indices].copy()
        active_amps = self.amplitudes[active_indices].copy()
        active_phases = self.phases[active_indices]

        # Apply brightness filter directly to amplitudes (low-pass style)
        # Use ABSOLUTE oscillator positions (0 to num_oscillators) for consistency
        if self.brightness < 1.0:
            # Use absolute position in full oscillator range
            x = active_indices / max(self.num_oscillators - 1, 1)  # 0-1 based on position
            # Cutoff position based on brightness
            cutoff = 0.05 + self.brightness * 0.95
            # Smooth rolloff above cutoff
            brightness_curve = np.clip(1.0 - (x - cutoff) / (1.0 - cutoff + 0.01), 0, 1) ** 2
            active_amps = active_amps * brightness_curve

        # Apply tilt directly to amplitudes (pivot around center)
        # Use ABSOLUTE oscillator positions for consistent behavior
        # Symmetric: +/- 6dB max to avoid drastic volume changes
        if abs(self.tilt) > 0.01:
            # Use absolute position: 0 = lowest osc, 1 = highest osc
            x = active_indices / max(self.num_oscillators - 1, 1)
            x = 2 * x - 1  # Convert to -1 to +1 range
            tilt_raw = self.tilt * x  # -1 to +1 range
            # Symmetric +/- 6dB for more predictable volume
            tilt_db = tilt_raw * 6
            tilt_curve = 10 ** (tilt_db / 20)
            active_amps = active_amps * tilt_curve

        # Apply spread/detune
        if self.spread > 0:
            detune = self._detune_offsets[active_indices] * self.spread * 0.03  # Max 3% detune
            active_freqs = active_freqs * (1.0 + detune)

        # Phase increments for each oscillator
        phase_increments = 2 * np.pi * active_freqs / self.sample_rate

        # Generate samples (vectorized across all oscillators)
        t = np.arange(num_samples)

        # Create 2D phase array: [num_oscillators, num_samples]
        wave_phases = active_phases[:, np.newaxis] + phase_increments[:, np.newaxis] * t

        # Generate all waveforms at once and weight by amplitudes
        waves = self._generate_waveform(wave_phases)  # [num_oscillators, num_samples]
        output = np.sum(active_amps[:, np.newaxis] * waves, axis=0)

        # Update all phases at once (wrap to prevent overflow)
        self.phases[active_indices] = (active_phases + phase_increments * num_samples) % (2 * np.pi)

        # Normalize by number of active oscillators to prevent clipping
        # Use gentler normalization - sqrt is too aggressive for many oscillators
        num_active = len(active_indices)
        if num_active > 1:
            # Softer normalization: divide by num_active^0.3 instead of sqrt (^0.5)
            # This keeps more volume while still preventing clipping
            output /= (num_active ** 0.3)

        # Apply output gain (reduced to prevent clipping when mixing)
        output *= 0.7

        # Add sub-oscillator for warmth/body
        if self.sub_level > 0.01:
            # Get the fundamental frequency (lowest active or harmonic fundamental)
            if self.harmonic_mode:
                sub_freq = self.fundamental * (2.0 ** self.sub_octave)
            else:
                sub_freq = self.min_freq * (2.0 ** self.sub_octave)

            # Clamp to audible range
            sub_freq = max(20.0, min(sub_freq, 200.0))

            # Generate sub oscillator (pure sine for clean low end)
            sub_phase_inc = 2 * np.pi * sub_freq / self.sample_rate
            sub_phases = self.sub_phase + sub_phase_inc * np.arange(num_samples)
            sub_osc = np.sin(sub_phases) * self.sub_level

            # Update phase
            self.sub_phase = (self.sub_phase + sub_phase_inc * num_samples) % (2 * np.pi)

            # Mix sub with main output
            output += sub_osc

        return output.astype(np.float32)

    def set_smoothing(self, value):
        """Set amplitude smoothing (0.01 = slow/pad-like, 1.0 = fast/percussive)."""
        self.smoothing = np.clip(value, 0.01, 1.0)

    def set_brightness(self, value):
        """Set brightness (0 = dark/muffled, 1 = bright/full)."""
        self._target_brightness = np.clip(value, 0.0, 1.0)

    def set_spread(self, value):
        """Set spread/detune amount (0 = unison, 1 = full chorus)."""
        self._target_spread = np.clip(value, 0.0, 1.0)

    def set_waveform(self, waveform):
        """Set oscillator waveform: 'sine', 'triangle', 'saw', 'square'."""
        if waveform in ('sine', 'triangle', 'saw', 'square'):
            self.waveform = waveform

    def set_tilt(self, value):
        """Set spectral tilt (-1 = boost lows, 0 = neutral, +1 = boost highs)."""
        self._target_tilt = np.clip(value, -1.0, 1.0)

    def set_sub_level(self, value):
        """Set sub-oscillator level (0 = off, 1 = full)."""
        self._target_sub_level = np.clip(value, 0.0, 1.0)

    def set_sub_octave(self, octave):
        """Set sub-oscillator octave (-1 = one below, -2 = two below)."""
        self.sub_octave = int(np.clip(octave, -2, -1))

    def set_fundamental(self, freq):
        """Set fundamental frequency for harmonic mode."""
        self.fundamental = np.clip(freq, 20, 2000)
        if self.harmonic_mode:
            self.set_harmonic_mode(True, self.fundamental)

    def sync_to_fundamental(self, freq, octave_offset=0):
        """
        Sync to a global fundamental frequency.
        Enables harmonic mode and sets the fundamental with octave offset.

        Args:
            freq: Base fundamental frequency in Hz
            octave_offset: Octave shift (-3 to +3)
        """
        synced_freq = freq * (2.0 ** octave_offset)
        # Allow very low fundamentals (harmonics will still be audible)
        # e.g., 10 Hz fundamental has 20 Hz, 30 Hz, 40 Hz... harmonics
        synced_freq = np.clip(synced_freq, 5, 2000)
        self.set_harmonic_mode(True, synced_freq)

    def unsync(self):
        """
        Unsync from global fundamental - disable harmonic mode.
        Returns to free frequency range mode.
        """
        self.set_harmonic_mode(False)

    def reset(self):
        """Reset oscillator state."""
        self.phases = np.zeros(self.num_oscillators)
        self.amplitudes = np.zeros(self.num_oscillators)
        self.target_amplitudes = np.zeros(self.num_oscillators)
        self._detune_offsets = np.random.uniform(-1, 1, self.num_oscillators)
        self.brightness = 1.0
        self._target_brightness = 1.0
        self.tilt = 0.0
        self._target_tilt = 0.0
        self.spread = 0.0
        self._target_spread = 0.0
        self.sub_level = 0.0
        self._target_sub_level = 0.0
        self.sub_phase = 0.0
        self.frequencies = self._calculate_frequencies()
        self._target_frequencies = self.frequencies.copy()
        self._target_min_freq = self.min_freq
        self._target_max_freq = self.max_freq
