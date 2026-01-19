"""
SoniFringe Configuration
Default settings and constants for the application.
"""

# Pattern Generation (720p default for better performance)
PATTERN_WIDTH = 1280
PATTERN_HEIGHT = 720
PATTERN_FPS = 30

# Default pattern parameters
DEFAULT_FRINGE_SPACING = 30.0
DEFAULT_CONTRAST = 0.8
DEFAULT_BEAM_WIDTH = 0.8
DEFAULT_CENTER = 0.5

# Audio settings (Phase 2)
SAMPLE_RATE = 48000
BLOCK_SIZE = 2048  # Larger buffer for more stable audio (43ms latency)
NUM_CHANNELS = 1

# FFT Analysis
FFT_SIZE = 512
WINDOW_TYPE = 'hann'

# Frequency mapping (spatial to audio)
MIN_AUDIO_FREQ = 50
MAX_AUDIO_FREQ = 5000

# Synthesis
NUM_OSCILLATORS = 64
AMPLITUDE_SMOOTHING = 0.1
AMPLITUDE_THRESHOLD = 0.01
