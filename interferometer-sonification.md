# Interferometer Sonification System
## Technical Documentation for Real-Time Audio-Visual Performance

---

## Project Overview

### Concept
A real-time sonification system that converts optical interference patterns into audio synthesis for live performance. The system captures interference fringes from a custom-built interferometer via camera, analyzes their spatial frequency content, and directly generates sound where the physical structure of the light patterns determines the sonic output.

### Artistic Context
The performance centers on the act of mirror alignment in an interferometer setup. As mirrors are adjusted, interference patterns shift and evolve, creating dynamic audio that responds to subtle optical changes. Imperfect, low-contrast patterns are embraced as part of the aesthetic, where the struggle for alignment becomes an audible narrative.

### Core Philosophy
Direct mapping of physical phenomena to sound - the spatial periodicity of interference fringes literally becomes audio frequency content. No arbitrary mappings; the physics drives the synthesis.

---

## Technical Goals

### Primary Objectives
1. Capture real-time video of interference patterns via camera
2. Extract spatial frequency information from the patterns
3. Map spatial frequencies directly to audio frequencies
4. Generate sound using additive synthesis where each fringe component creates an oscillator
5. Detect temporal changes (fringe motion) and use as beat frequencies/modulation
6. Maintain low latency (<100ms) for responsive performer feedback
7. Run stably for performance duration (30-60 minutes)

### Secondary Features
- FM synthesis layer using phase gradient information
- Visual feedback showing analysis (optional, for debugging/projection)
- Parameter controls for frequency range mapping
- Basic filtering/effects chain compatibility
- OSC output capability for external control (future enhancement)

---

## System Architecture

### High-Level Pipeline

```
Camera Input (HDMI/USB)
    ↓
OpenCV Frame Capture (30-60 fps)
    ↓
Region/Line Extraction
    ↓
Spatial FFT Analysis
    ↓
Frequency Mapping (spatial → audio)
    ↓
Additive Synthesis Engine
    ↓
Beat Frequency Detection (frame-to-frame)
    ↓
FM Modulation (optional)
    ↓
Audio Output (48kHz, low latency)
```

### Threading Model

**Thread 1: Camera Capture & Analysis**
- Captures frames from camera
- Extracts line/region of interest
- Performs FFT analysis
- Updates shared data structure
- Runs at camera frame rate (30-60 fps)

**Thread 2: Audio Synthesis**
- Reads latest FFT data from shared buffer
- Generates audio samples in real-time
- Runs at audio sample rate (48kHz)
- High-priority thread for glitch-free audio

**Synchronization**
- Lock-free ring buffer or atomic operations
- Audio thread never blocks on video processing
- Graceful degradation if video processing slows

---

## Implementation Details

### Hardware Requirements

**Camera:**
- USB webcam or HDMI capture device
- Minimum 30fps, 60fps preferred
- Resolution: 640x480 or higher (even 320x240 works)
- Good low-light sensitivity helpful for low-contrast patterns
- Manual exposure control beneficial

**Computer:**
- Multi-core processor (audio/video threading)
- 8GB+ RAM
- USB 3.0 or HDMI capture card
- Low-latency audio interface (optional but recommended)

**Audio Output:**
- Built-in audio works for testing
- External audio interface preferred for performance (lower latency)
- Class-compliant USB audio interfaces work well

### Software Stack

**Core Libraries:**
```
opencv-python (cv2) - camera capture and image processing
numpy - numerical operations and FFT
scipy - signal processing and filtering
sounddevice - low-latency audio I/O
```

**Optional/Supporting:**
```
pyo - advanced audio synthesis (alternative approach)
python-osc - OSC communication
matplotlib - visualization during development
```

### Camera Capture Module

**Responsibilities:**
- Initialize camera with optimal settings
- Capture frames continuously
- Handle dropped frames gracefully
- Provide frame rate monitoring

**Key Considerations:**
- Set manual exposure to prevent auto-adjustment during performance
- Disable auto-focus if camera has it
- Use grayscale mode to reduce processing overhead
- Implement frame skipping if processing can't keep up

**Implementation Strategy:**
```python
# Pseudo-code structure
class CameraCapture:
    def __init__(self, device_id, resolution, fps):
        # Initialize camera with cv2.VideoCapture
        # Set properties: resolution, fps, exposure
        
    def get_frame(self):
        # Return latest grayscale frame
        # Non-blocking for audio thread
        
    def run(self):
        # Continuous capture loop in separate thread
```

### Spatial Analysis Module

**Line Extraction:**
- Extract horizontal line through center of frame
- Or extract vertical line for different fringe orientation
- Or extract radial profile for circular patterns
- Configurable ROI (region of interest) selection

**FFT Processing:**
- 1D FFT of extracted line (typically 256-1024 points)
- Window function applied (Hann or Blackman) to reduce spectral leakage
- Magnitude spectrum extracted
- DC component removed or attenuated

**Frequency Range Selection:**
- Low spatial frequencies = large-scale pattern features
- High spatial frequencies = fine fringe detail
- Typical useful range: 5-100 cycles across image width
- Maps to audio range: 50-5000 Hz (configurable)

**Implementation Strategy:**
```python
# Pseudo-code
def analyze_frame(frame):
    # Extract line from frame (e.g., middle row)
    line = frame[height//2, :]
    
    # Apply window function
    windowed = line * window_function
    
    # FFT
    spectrum = np.fft.rfft(windowed)
    magnitudes = np.abs(spectrum)
    
    # Remove DC and very low frequencies
    magnitudes[0:3] = 0
    
    # Normalize
    magnitudes = magnitudes / np.max(magnitudes)
    
    return magnitudes
```

### Audio Synthesis Engine

**Additive Synthesis Approach:**
- Each FFT bin becomes an oscillator
- Bin magnitude → oscillator amplitude
- Bin frequency → oscillator frequency (scaled to audio range)
- Generate sum of sine waves

**Frequency Mapping:**
```
spatial_freq_index → audio_frequency_hz

Example mapping:
FFT bin 5 → 50 Hz
FFT bin 10 → 100 Hz
FFT bin 50 → 500 Hz
etc.

Mapping formula:
audio_freq = min_freq + (bin_index / num_bins) * (max_freq - min_freq)
```

**Oscillator Bank:**
- Maintain phase accumulators for each oscillator
- Update phases each sample based on frequency
- Sum all oscillators for final output
- Apply envelope smoothing to prevent clicks when amplitudes change

**Optimization:**
- Pre-calculate sine wave lookup table
- Only compute oscillators with significant amplitude (>threshold)
- Use NumPy vectorization where possible

**Implementation Strategy:**
```python
# Pseudo-code
class AdditiveOscillatorBank:
    def __init__(self, num_oscillators, sample_rate):
        self.phases = np.zeros(num_oscillators)
        self.frequencies = np.linspace(min_freq, max_freq, num_oscillators)
        self.amplitudes = np.zeros(num_oscillators)
        
    def update_amplitudes(self, fft_magnitudes):
        # Smooth transition to new amplitudes
        self.amplitudes = lerp(self.amplitudes, fft_magnitudes, smoothing)
        
    def generate_samples(self, num_samples):
        output = np.zeros(num_samples)
        for i, (freq, amp, phase) in enumerate(zip(frequencies, amplitudes, phases)):
            if amp > threshold:
                # Generate sine wave for this oscillator
                t = np.arange(num_samples) / sample_rate
                output += amp * np.sin(2 * np.pi * freq * t + phase)
                # Update phase
                self.phases[i] += 2 * np.pi * freq * num_samples / sample_rate
        return output
```

### Beat Frequency Detection

**Concept:**
As mirrors are adjusted, interference fringes move across the field of view. The rate of this motion creates audible beating.

**Approach 1: Cross-Correlation**
- Compare current line with previous line
- Cross-correlation reveals shift amount
- Shift rate → beat frequency

**Approach 2: Phase Tracking**
- Track phase of dominant FFT components over time
- Phase velocity → frequency modulation

**Approach 3: Intensity Modulation**
- Monitor total intensity at fixed point
- As fringes move, intensity oscillates
- This oscillation directly creates beats

**Implementation:**
- Calculate frame-to-frame difference
- Use as global amplitude modulation
- Or create separate low-frequency oscillator at beat rate

### FM Synthesis Layer

**Concept:**
Use irregularities and phase gradients in the pattern to create FM sidebands, adding timbral complexity.

**Implementation:**
- Calculate phase gradient across interference pattern
- Use as modulation index for FM
- Chaotic patterns → higher modulation depth → richer timbre

**Simple Approach:**
- Take standard deviation of line intensities as FM amount
- Use low-frequency component as modulator
- Use mid-frequency component as carrier

---

## Code Structure

### Recommended File Organization

```
interferometer_sonification/
├── main.py                 # Entry point, coordination
├── camera.py              # Camera capture class
├── analyzer.py            # FFT and spatial analysis
├── synthesizer.py         # Audio synthesis engine
├── config.py              # Configuration parameters
├── utils.py               # Helper functions
└── requirements.txt       # Python dependencies
```

### Configuration Parameters

**Camera Settings:**
- `CAMERA_ID` - device index (0 for default)
- `CAMERA_WIDTH` - resolution width (640)
- `CAMERA_HEIGHT` - resolution height (480)
- `CAMERA_FPS` - target frame rate (30)
- `EXPOSURE` - manual exposure value

**Audio Settings:**
- `SAMPLE_RATE` - 48000 Hz
- `BLOCK_SIZE` - samples per callback (512 or 1024)
- `NUM_CHANNELS` - 1 (mono) or 2 (stereo)

**Analysis Settings:**
- `FFT_SIZE` - 512 or 1024
- `LINE_POSITION` - 0.5 (center of frame)
- `WINDOW_TYPE` - 'hann' or 'blackman'

**Synthesis Settings:**
- `MIN_FREQUENCY` - 50 Hz
- `MAX_FREQUENCY` - 5000 Hz
- `NUM_OSCILLATORS` - typically matches FFT_SIZE // 2
- `AMPLITUDE_SMOOTHING` - 0.1 (0 = instant, 1 = no change)
- `AMPLITUDE_THRESHOLD` - 0.01 (ignore quiet oscillators)

**Performance Settings:**
- `ENABLE_BEAT_DETECTION` - True/False
- `ENABLE_FM_SYNTHESIS` - True/False
- `SHOW_VISUALIZATION` - True/False (for debugging)

---

## Implementation Roadmap

### Phase 1: Basic Pipeline (Minimal Viable Performance)
1. Camera capture with OpenCV
2. Line extraction from center of frame
3. FFT analysis of line
4. Simple additive synthesis (10-20 oscillators)
5. Audio output via sounddevice
6. Test with actual interferometer

### Phase 2: Optimization & Stability
1. Implement proper threading model
2. Add amplitude smoothing to prevent clicks
3. Optimize oscillator bank (vectorization, thresholding)
4. Add frame rate and latency monitoring
5. Stress test for 60-minute runtime

### Phase 3: Enhanced Features
1. Beat frequency detection from frame differences
2. FM synthesis layer using phase information
3. Multiple line extraction (stereo or chorus effect)
4. Configurable frequency mapping curves
5. Save/load preset configurations

### Phase 4: Performance Features
1. Visual feedback overlay on interference pattern
2. OSC output for controlling external systems
3. MIDI control input for parameters
4. Recording/playback of sessions
5. Emergency "freeze" mode if camera fails

---

## Example Usage Workflow

### Setup
1. Position camera to capture interference pattern
2. Launch Python application
3. Adjust camera exposure for good pattern visibility
4. Configure frequency range for desired timbral palette
5. Test mirror adjustments and listen to audio response

### Performance
1. Begin with mirrors misaligned (complex, noisy audio)
2. Gradually adjust mirrors toward alignment
3. Audio evolves from chaotic to pure tones as fringes sharpen
4. Spatial frequency content directly audible as harmonics
5. Fringe motion creates rhythmic beating
6. Explore different alignment states for varying sonic textures

### Troubleshooting During Performance
- If audio dropouts occur: reduce NUM_OSCILLATORS
- If response is sluggish: reduce FFT_SIZE or camera resolution
- If patterns too faint: increase camera exposure or decrease AMPLITUDE_THRESHOLD
- If sound too harsh: reduce MAX_FREQUENCY or add post-processing filter

---

## Testing & Development Strategy

### Simulated Testing
- Create synthetic interference patterns (sine waves, moiré patterns)
- Test FFT analysis pipeline with known inputs
- Validate frequency mapping accuracy
- Test audio synthesis independently

### Integration Testing
- Use recorded video of interference patterns
- Playback video as camera input for repeatable testing
- Profile performance to identify bottlenecks
- Test threading and synchronization

### Live Testing
- Start with stable alignment for consistent pattern
- Gradually introduce motion and misalignment
- Listen for artifacts, glitches, latency issues
- Refine parameters based on aesthetic feedback

---

## Performance Optimization Tips

### Video Processing
- Use grayscale mode (3x faster than color)
- Reduce resolution if frame rate suffers
- Process every Nth frame if necessary
- Pre-allocate arrays to avoid garbage collection

### Audio Synthesis
- Use lookup tables for sine waves
- Threshold oscillators below audible level
- Vectorize operations with NumPy
- Consider Numba JIT compilation for critical loops

### General
- Profile code with cProfile to find bottlenecks
- Use `multiprocessing` if needed for parallel processing
- Monitor CPU usage during performance
- Test on actual performance computer, not just development machine

---

## Future Enhancements

### Technical
- GPU acceleration for FFT or image processing
- Machine learning for pattern classification/stability detection
- Multiple camera inputs for more complex mapping
- Network streaming for distributed performance

### Artistic
- Spatialization based on fringe position
- Multiple simultaneous analysis regions (polyphonic)
- Integration with modular synthesis via CV/Gate
- Recording and looping of "golden moments"
- Collaboration with live video processing

### Analysis
- 2D FFT for full spatial frequency analysis
- Phase information for additional synthesis parameters
- Color fringe analysis if using white light interferometer
- Pattern stability metrics for compositional structure

---

## Conclusion

This system provides a direct, physical mapping between optical interference phenomena and audio synthesis. The beauty lies in its simplicity: the literal periodicity of light fringes becomes the frequency content of sound. As a performer adjusts mirrors, they sculpt both the visual and sonic landscapes simultaneously, with the computer acting as a transparent mediator rather than an interpretive layer.

The technical implementation balances real-time responsiveness with stability, allowing the performer to focus on the physical act of alignment while the system faithfully translates optical structure into audio. The result is an instrument where physics, optics, and acoustics converge into a unified performance experience.