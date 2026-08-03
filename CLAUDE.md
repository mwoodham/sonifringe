# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

SoniFringe is a real-time interferometer sonification system that converts optical interference patterns into live audio synthesis. The system captures interference fringes via camera, analyzes spatial frequency content with FFT, and generates sound where fringe periodicity directly determines audio frequencies.

## Commands

```bash
# Install dependencies
pip install -r requirements.txt

# Run the application
python -m sonifringe
# or
python sonifringe.py

# Build macOS app bundle (creates SoniFringe.app)
python create_macos_app.py
```

No test suite exists in this project.

## Architecture

### Signal Flow Pipeline

```
Camera Capture (30-60fps, threaded)
        ↓
FFT Analysis (512-bin spatial frequency extraction)
        ↓
4-Channel Audio Mixer
├── Additive Synth (64 oscillators, FFT bins → sine oscillators)
├── Waveform Synth (line profile → wavetable)
├── FM Synth (pattern chaos → modulation depth)
└── Motion Synth (frame-to-frame difference → noise/pulses)
        ↓
Audio Engine (48kHz, 2048-byte blocks, ~43ms latency)
```

### Threading Model

- **Video Thread**: Camera capture and FFT analysis
- **Audio Thread**: Real-time synthesis callback (high priority, sounddevice)
- **MIDI Thread**: Input listener with 10Hz polling
- **UI Thread**: PyQt6 event loop

Thread-safe locks synchronize FFT data, line profiles, and motion values between threads.

### Key Modules

| Path | Purpose |
|------|---------|
| `sonifringe/app.py` | Main PyQt6 application window integrating all subsystems (2500+ lines) |
| `sonifringe/audio/engine.py` | Low-latency audio callback with soft limiting |
| `sonifringe/audio/additive.py` | 64-oscillator additive synthesis from FFT bins |
| `sonifringe/audio/waveform.py` | Wavetable synthesis using line profile as waveform |
| `sonifringe/audio/fm.py` | FM synthesis driven by pattern chaos |
| `sonifringe/audio/motion.py` | Motion detection → tremolo/noise synthesis |
| `sonifringe/audio/mixer.py` | 4-channel mixer with levels/mutes/solos |
| `sonifringe/analysis/fft.py` | Spatial frequency analysis with windowing and smoothing |
| `sonifringe/capture/camera.py` | Threaded camera capture with image corrections |
| `sonifringe/midi/` | MIDI CC input, learning, and parameter mapping |
| `sonifringe/widgets/` | Custom Qt widgets for displays and MIDI-aware controls |

### Configuration Constants

Default values in `sonifringe/config.py`:
- Pattern: 1280×720 @ 30fps
- Audio: 48kHz sample rate, 2048-byte blocks
- Synthesis: 64 oscillators, 50-5000 Hz range
- Analysis: 512-bin FFT with Hann window

### Persistent State

User data stored in `~/.sonifringe/`:
- `audio_presets.json` - 8 saveable audio preset slots
- `midi_mappings.json` - MIDI CC to parameter assignments

## Development Notes

- The main app.py is a large integration class that connects all subsystems via Qt signals/slots
- All synthesis engines implement a common pattern: receive FFT/line data, produce audio samples
- MIDI-mappable widgets (`LabeledSlider`, `MidiCheckBox`) support right-click context menu for MIDI learn
- Audio engine uses soft limiting (threshold 0.95) to prevent clipping
- Camera capture includes macOS-specific code for camera name discovery via PyObjC
