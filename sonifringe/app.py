"""
SoniFringe Main Application Window
"""

import numpy as np
import cv2
from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QGroupBox, QTabWidget, QFrame, QSplitter,
    QComboBox, QCheckBox, QPushButton, QScrollArea, QDoubleSpinBox,
    QGridLayout
)
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QIcon, QShortcut, QKeySequence

from .generator import InterferenceGenerator
from .analysis import FFTAnalyzer
from .audio import AudioEngine, Mixer, PresetManager
from .capture import CameraCapture
from .midi import MidiInputThread, MidiOutputPort, MidiMappingManager, MidiLearnController
from .widgets import (
    LabeledSlider, PatternDisplay, LineProfileDisplay,
    FFTDisplay, MixerWidget, MidiCheckBox, MidiButton,
    AnalysisTerminal, AudioVisualizer
)


class SoniFringeWindow(QMainWindow):
    """Main application window for SoniFringe."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("SoniFringe - Interferometer Sonification")
        self.setMinimumSize(1360, 800)

        # Set application icon
        self._setup_icon()

        # Initialize pattern generator at configured resolution
        from .config import PATTERN_WIDTH, PATTERN_HEIGHT
        self.generator = InterferenceGenerator(PATTERN_WIDTH, PATTERN_HEIGHT)

        # Initialize FFT analyzer
        self.analyzer = FFTAnalyzer(fft_size=512)

        # Initialize audio engine and mixer
        self.audio_engine = AudioEngine()
        self.mixer = Mixer(sample_rate=self.audio_engine.sample_rate)
        self.audio_engine.mixer = self.mixer

        # Initialize preset manager
        self.preset_manager = PresetManager()
        self._preset_save_mode = False
        self._last_update_time = None

        # Initialize MIDI system
        self.midi_input = MidiInputThread()
        self.midi_output = MidiOutputPort()
        self.midi_mapping = MidiMappingManager()
        self.midi_mapping.set_output_port(self.midi_output)
        self.midi_learn = MidiLearnController(self.midi_mapping)

        # Initialize camera capture
        self.camera = CameraCapture()
        self.source_blend = 0.0  # 0 = simulator, 1 = camera

        # Animation state
        self.animating = False
        self.animation_speed = 0.05

        # Previous line for motion detection
        self._prev_line = None

        # Smoothed line position (inverted: fader up = line up)
        self._line_pos_target = 0.5
        self._line_pos_current = 0.5

        # Setup UI
        self._setup_ui()

        # Setup status bar for performance monitoring
        self._setup_status_bar()

        # Setup update timer (pattern + analysis)
        self.timer = QTimer()
        self.timer.timeout.connect(self._update_pattern)
        self.timer.start(16)  # ~60 fps for smoother UI

        # Setup meter update timer (faster for smooth meters)
        self.meter_timer = QTimer()
        self.meter_timer.timeout.connect(self._update_meters)
        self.meter_timer.start(50)  # 20 fps for meters

        # Setup MIDI processing timer (100Hz for responsive control)
        self.midi_timer = QTimer()
        self.midi_timer.timeout.connect(self._process_midi)
        self.midi_timer.start(10)

        # Setup MIDI widget registration and signals
        self._setup_midi()

        # Setup keyboard shortcuts
        self._setup_shortcuts()

        # Load last session (if exists)
        self._load_session()

        # Initial pattern
        self._update_pattern()

    def _setup_ui(self):
        """Setup the user interface."""
        central = QWidget()
        self.setCentralWidget(central)

        # Main layout with splitter
        main_layout = QHBoxLayout(central)
        main_layout.setContentsMargins(8, 8, 8, 2)
        main_layout.setSpacing(6)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        main_layout.addWidget(splitter)

        # Left side - Pattern display
        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(4)

        # Pattern display
        pattern_frame = QFrame()
        pattern_frame.setObjectName("pattern_frame")
        pattern_layout = QVBoxLayout(pattern_frame)
        pattern_layout.setContentsMargins(4, 4, 4, 4)

        self.pattern_display = PatternDisplay()
        pattern_layout.addWidget(self.pattern_display)
        left_layout.addWidget(pattern_frame, stretch=1)

        # Line profile display
        line_frame = QFrame()
        line_frame.setObjectName("line_frame")
        line_layout = QVBoxLayout(line_frame)
        line_layout.setContentsMargins(4, 4, 4, 4)

        line_label = QLabel("Extracted Line Profile")
        line_label.setStyleSheet("color: #50a090; font-size: 10px;")
        line_layout.addWidget(line_label)

        self.line_display = LineProfileDisplay()
        line_layout.addWidget(self.line_display)
        left_layout.addWidget(line_frame)

        # FFT display
        fft_frame = QFrame()
        fft_frame.setObjectName("fft_frame")
        fft_layout = QVBoxLayout(fft_frame)
        fft_layout.setContentsMargins(4, 4, 4, 4)

        fft_label = QLabel("FFT Spectrum (Spatial Frequencies)")
        fft_label.setStyleSheet("color: #50a090; font-size: 10px;")
        fft_layout.addWidget(fft_label)

        self.fft_display = FFTDisplay()
        fft_layout.addWidget(self.fft_display)
        left_layout.addWidget(fft_frame)

        # Analysis terminal
        self.analysis_terminal = AnalysisTerminal()
        left_layout.addWidget(self.analysis_terminal)

        # Audio visualizer (scope + synth activity)
        self.audio_visualizer = AudioVisualizer()
        left_layout.addWidget(self.audio_visualizer)

        splitter.addWidget(left_widget)

        # Right side - Controls
        right_widget = QWidget()
        right_widget.setMaximumWidth(480)
        right_layout = QVBoxLayout(right_widget)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(8)

        # Macro controls at top (always visible)
        right_layout.addWidget(self._create_macro_controls())

        # Global MIDI activity indicator - shows the last parameter touched via MIDI,
        # across all tabs, so it can be read at a glance during performance.
        self.midi_activity_label = QLabel("MIDI: —")
        self.midi_activity_label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.midi_activity_label.setStyleSheet(
            "QLabel { background-color: #1e1e1e; color: #6a6a6a; padding: 4px 8px;"
            " border-radius: 4px; font-family: 'Menlo', 'Monaco', 'Courier New';"
            " font-size: 13px; }")
        self.midi_activity_label.setToolTip("Last parameter changed via MIDI (any tab).")
        right_layout.addWidget(self.midi_activity_label)

        # Tab widget for organized controls
        tabs = QTabWidget()
        right_layout.addWidget(tabs)

        # === Input Tab (Camera/Simulator blend) ===
        tabs.addTab(self._create_input_tab(), "Input")

        # === Simulator Tab ===
        tabs.addTab(self._create_simulator_tab(), "Simulator")

        # === Analysis Tab ===
        tabs.addTab(self._create_analysis_tab(), "Analysis")

        # === Sonification Tab ===
        tabs.addTab(self._create_sonification_tab(), "Sonification")

        splitter.addWidget(right_widget)

        # Set initial splitter sizes
        splitter.setSizes([800, 480])

        # Reflect synth/engine defaults in the freshly-built UI (e.g. spacing->pitch,
        # contrast->brightness). Without a saved session this is the only sync, so
        # the checkboxes match the actual synth state from the start.
        self._sync_ui_from_mixer(skip_midi_feedback=True)

    def _create_macro_controls(self):
        """Create macro control sliders for performance adjustments."""
        frame = QFrame()
        frame.setObjectName("macro_frame")
        frame.setStyleSheet("""
            #macro_frame {
                background-color: #1a1a2a;
                border: 1px solid #333;
                border-radius: 4px;
                padding: 4px;
            }
        """)

        layout = QVBoxLayout(frame)
        layout.setContentsMargins(8, 6, 8, 6)
        layout.setSpacing(4)

        # Header
        header = QLabel("Performance Macros")
        header.setStyleSheet("font-weight: bold; font-size: 11px; color: #80a0c0;")
        header.setToolTip("Macro controls that adjust multiple parameters at once.\n"
                         "These are relative nudges - moving up/down adjusts\n"
                         "target parameters by the same delta.")
        layout.addWidget(header)

        # Horizontal layout for the three macros
        macros_row = QHBoxLayout()
        macros_row.setSpacing(12)

        # Track previous values for delta calculation
        self._macro_prev_values = {}

        # Complexity macro (harmonic richness)
        self.macro_complexity = LabeledSlider("Complexity", 0, 1, 0.5, decimals=2)
        self.macro_complexity.setToolTip("Harmonic complexity across all synths.\n"
                                         "Affects: Wave Fold, FM Depth, Op2 Amount")
        self.macro_complexity.setMidiParamId("macro_complexity")
        self._macro_prev_values['complexity'] = 0.5
        self.macro_complexity.valueChanged.connect(
            lambda v: self._on_macro_changed('complexity', v))
        macros_row.addWidget(self.macro_complexity)

        # Texture macro (movement/grain)
        self.macro_texture = LabeledSlider("Texture", 0, 1, 0.5, decimals=2)
        self.macro_texture.setToolTip("Movement and grain across all synths.\n"
                                      "Affects: Add Spread, Wave Spread, FM Chaos, Smoothing (inverse)")
        self.macro_texture.setMidiParamId("macro_texture")
        self._macro_prev_values['texture'] = 0.5
        self.macro_texture.valueChanged.connect(
            lambda v: self._on_macro_changed('texture', v))
        macros_row.addWidget(self.macro_texture)

        # Harshness macro (aggressive character)
        self.macro_harshness = LabeledSlider("Harshness", 0, 1, 0.5, decimals=2)
        self.macro_harshness.setToolTip("Brightness and aggression across all synths.\n"
                                        "Affects: Brightness, Tilt, Wave Fold, FM Feedback")
        self.macro_harshness.setMidiParamId("macro_harshness")
        self._macro_prev_values['harshness'] = 0.5
        self.macro_harshness.valueChanged.connect(
            lambda v: self._on_macro_changed('harshness', v))
        macros_row.addWidget(self.macro_harshness)

        layout.addLayout(macros_row)
        return frame

    def _on_macro_changed(self, macro_name, new_value):
        """Handle macro slider change - apply delta to controlled parameters."""
        prev_value = self._macro_prev_values.get(macro_name, 0.5)
        delta = new_value - prev_value
        self._macro_prev_values[macro_name] = new_value

        if abs(delta) < 0.001:
            return  # No significant change

        # Define macro mappings: (widget, sensitivity, min, max, synth_name, method_name)
        # Sensitivity = fraction of target range to adjust per full macro sweep
        # e.g., 1.0 means full macro movement adjusts target by 100% of its range
        # Positive = same direction, negative = inverse
        macro_mappings = {
            'complexity': [
                (self.wave_fold, 1.0, 0.0, 1.0, 'waveform', 'set_fold_amount'),
                (self.fm_depth, 1.0, 0.0, 40.0, 'fm', 'set_max_mod_index'),
                (self.fm_op2_amount, 1.0, 0.0, 1.0, 'fm', 'set_op2_amount'),
            ],
            'texture': [
                (self.add_spread, 1.0, 0.0, 1.0, 'additive', 'set_spread'),
                (self.wave_spread, 1.0, 0.0, 1.0, 'waveform', 'set_spread'),
                (self.fm_chaos, 1.0, 0.0, 1.0, 'fm', 'set_chaos_response'),
                (self.wave_smoothing, -0.8, 0.0, 1.0, 'waveform', 'set_smoothing'),  # Inverse
            ],
            'harshness': [
                (self.add_brightness, 1.0, 0.0, 1.0, 'additive', 'set_brightness'),
                (self.add_tilt, 1.0, -1.0, 1.0, 'additive', 'set_tilt'),
                (self.wave_brightness, 1.0, 0.0, 1.0, 'waveform', 'set_brightness'),
                (self.wave_fold, 0.8, 0.0, 1.0, 'waveform', 'set_fold_amount'),
                (self.fm_feedback, 0.8, 0.0, 1.0, 'fm', 'set_feedback'),
            ],
        }

        mappings = macro_mappings.get(macro_name, [])

        for widget, sensitivity, min_val, max_val, synth_name, method_name in mappings:
            # Calculate new value
            current = widget.value()
            adjustment = delta * sensitivity * (max_val - min_val)
            new_val = current + adjustment
            new_val = max(min_val, min(max_val, new_val))  # Clamp

            # Update widget (block signals to prevent feedback)
            widget.blockSignals(True)
            widget.setValue(new_val)
            widget.blockSignals(False)

            # Apply to synth
            synth = self.mixer.get_synth(synth_name)
            if synth and hasattr(synth, method_name):
                getattr(synth, method_name)(new_val)

            # Send MIDI feedback for the affected parameter
            param_id = widget.getMidiParamId() if hasattr(widget, 'getMidiParamId') else None
            if param_id:
                self.midi_mapping.send_feedback_from_widget(param_id)

    def _create_input_tab(self):
        """Create the input source tab (camera/simulator blend)."""
        tab = QWidget()
        tab_layout = QVBoxLayout(tab)
        tab_layout.setContentsMargins(0, 0, 0, 0)

        # Scroll area for entire tab
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setStyleSheet("""
            QScrollArea { border: none; background: transparent; }
            QScrollArea > QWidget > QWidget { background: transparent; }
        """)

        # Container for all content
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setSpacing(8)
        layout.setContentsMargins(8, 8, 8, 8)

        # === Source Selection ===
        source_group = QGroupBox("Camera Source")
        source_layout = QVBoxLayout(source_group)

        # Device dropdown and scan button
        device_row = QHBoxLayout()
        device_row.addWidget(QLabel("Device:"))

        self.device_combo = QComboBox()
        self.device_combo.addItem("No devices found")
        device_row.addWidget(self.device_combo, stretch=1)

        self.scan_btn = QPushButton("Scan")
        self.scan_btn.clicked.connect(self._scan_devices)
        device_row.addWidget(self.scan_btn)

        source_layout.addLayout(device_row)

        # Start/Stop camera
        camera_row = QHBoxLayout()
        self.camera_btn = QPushButton("Start Camera")
        self.camera_btn.setCheckable(True)
        self.camera_btn.setStyleSheet("""
            QPushButton { padding: 8px; font-weight: bold; }
            QPushButton:checked { background-color: #4a7a4a; }
        """)
        self.camera_btn.toggled.connect(self._toggle_camera)
        camera_row.addWidget(self.camera_btn)

        self.camera_status = QLabel("Stopped")
        self.camera_status.setStyleSheet("color: #888; font-style: italic;")
        camera_row.addWidget(self.camera_status)

        source_layout.addLayout(camera_row)
        layout.addWidget(source_group)

        # === Source Blend ===
        blend_group = QGroupBox("Source Blend")
        blend_layout = QVBoxLayout(blend_group)

        # Blend slider with labels
        blend_label_row = QHBoxLayout()
        blend_label_row.addWidget(QLabel("SIMULATOR"))
        blend_label_row.addStretch()
        blend_label_row.addWidget(QLabel("CAMERA"))
        blend_layout.addLayout(blend_label_row)

        self.blend_slider = LabeledSlider("Blend", 0, 1, 0)
        self.blend_slider.valueChanged.connect(self._on_blend_changed)
        blend_layout.addWidget(self.blend_slider)

        # Quick blend buttons
        blend_btn_row = QHBoxLayout()
        self.snap_sim_btn = QPushButton("Snap to Simulator")
        self.snap_sim_btn.clicked.connect(lambda: self.blend_slider.setValue(0))
        blend_btn_row.addWidget(self.snap_sim_btn)

        self.snap_cam_btn = QPushButton("Snap to Camera")
        self.snap_cam_btn.clicked.connect(lambda: self.blend_slider.setValue(1))
        blend_btn_row.addWidget(self.snap_cam_btn)

        blend_layout.addLayout(blend_btn_row)

        # Resolution dropdown
        res_row = QHBoxLayout()
        res_row.addWidget(QLabel("Resolution:"))
        self.resolution_combo = QComboBox()
        self.resolution_combo.addItem("1280×720 (720p)", (1280, 720))
        self.resolution_combo.addItem("1920×1080 (1080p)", (1920, 1080))
        self.resolution_combo.addItem("2560×1440 (1440p)", (2560, 1440))
        self.resolution_combo.addItem("3840×2160 (4K)", (3840, 2160))
        self.resolution_combo.setCurrentIndex(0)  # Default to 720p for better performance
        self.resolution_combo.currentIndexChanged.connect(self._on_resolution_changed)
        res_row.addWidget(self.resolution_combo, stretch=1)
        blend_layout.addLayout(res_row)

        layout.addWidget(blend_group)

        # === Camera Corrections ===
        corrections_group = QGroupBox("Camera Corrections")
        corrections_layout = QVBoxLayout(corrections_group)

        self.cam_brightness = LabeledSlider("Brightness", -100, 100, 0, decimals=0)
        self.cam_brightness.valueChanged.connect(
            lambda v: self.camera.set_brightness(v))
        corrections_layout.addWidget(self.cam_brightness)

        self.cam_contrast = LabeledSlider("Contrast", 0.5, 4.0, 1.0)
        self.cam_contrast.valueChanged.connect(
            lambda v: self.camera.set_contrast(v))
        corrections_layout.addWidget(self.cam_contrast)

        # Flip options
        flip_row = QHBoxLayout()
        self.flip_h_check = QCheckBox("Flip Horizontal")
        self.flip_h_check.toggled.connect(self._on_flip_changed)
        flip_row.addWidget(self.flip_h_check)

        self.flip_v_check = QCheckBox("Flip Vertical")
        self.flip_v_check.toggled.connect(self._on_flip_changed)
        flip_row.addWidget(self.flip_v_check)
        corrections_layout.addLayout(flip_row)

        self.auto_contrast_check = QCheckBox("Auto-contrast (histogram equalization)")
        self.auto_contrast_check.toggled.connect(
            lambda v: self.camera.set_auto_contrast(v))
        corrections_layout.addWidget(self.auto_contrast_check)

        layout.addWidget(corrections_group)

        # === MIDI Control ===
        midi_group = QGroupBox("MIDI Control")
        midi_layout = QVBoxLayout(midi_group)

        # Device selection row
        midi_device_row = QHBoxLayout()
        midi_device_row.addWidget(QLabel("MIDI Input:"))

        self.midi_port_combo = QComboBox()
        self.midi_port_combo.addItem("No MIDI devices")
        midi_device_row.addWidget(self.midi_port_combo, stretch=1)

        self.midi_scan_btn = QPushButton("Scan")
        self.midi_scan_btn.clicked.connect(self._scan_midi_ports)
        midi_device_row.addWidget(self.midi_scan_btn)

        midi_layout.addLayout(midi_device_row)

        # Connect/Disconnect row
        midi_connect_row = QHBoxLayout()
        self.midi_connect_btn = QPushButton("Connect")
        self.midi_connect_btn.setCheckable(True)
        self.midi_connect_btn.toggled.connect(self._toggle_midi)
        midi_connect_row.addWidget(self.midi_connect_btn)

        self.midi_status = QLabel("Disconnected")
        self.midi_status.setObjectName("midiStatus")
        midi_connect_row.addWidget(self.midi_status, stretch=1)

        midi_layout.addLayout(midi_connect_row)

        # MIDI Learn row
        midi_learn_row = QHBoxLayout()
        self.midi_learn_btn = QPushButton("MIDI Learn")
        self.midi_learn_btn.setObjectName("midiLearnBtn")
        self.midi_learn_btn.setCheckable(True)
        self.midi_learn_btn.setToolTip(
            "Enable MIDI Learn mode (⌘M).\n"
            "Click a control, then move a MIDI CC to map it.\n"
            "Right-click a control to clear its mapping."
        )
        self.midi_learn_btn.toggled.connect(self._toggle_midi_learn)
        midi_learn_row.addWidget(self.midi_learn_btn)

        self.midi_mapping_count = QLabel("0 mappings")
        self.midi_mapping_count.setStyleSheet("color: #666;")
        midi_learn_row.addWidget(self.midi_mapping_count)

        midi_learn_row.addStretch()

        self.midi_clear_all_btn = QPushButton("Clear All")
        self.midi_clear_all_btn.setToolTip("Clear all MIDI mappings")
        self.midi_clear_all_btn.clicked.connect(self._clear_all_midi_mappings)
        midi_learn_row.addWidget(self.midi_clear_all_btn)

        midi_layout.addLayout(midi_learn_row)

        # MIDI options row
        midi_options_row = QHBoxLayout()
        self.midi_invert_toggles = QCheckBox("Invert Toggle LEDs")
        self.midi_invert_toggles.setToolTip(
            "Invert the on/off logic for MIDI toggle buttons.\n"
            "Use this if your controller's LEDs are backwards\n"
            "(e.g., LED on when checkbox is off)."
        )
        self.midi_invert_toggles.toggled.connect(
            lambda v: MidiCheckBox.set_global_invert(v))
        midi_options_row.addWidget(self.midi_invert_toggles)
        midi_options_row.addStretch()
        midi_layout.addLayout(midi_options_row)

        layout.addWidget(midi_group)

        # === Region of Interest ===
        roi_group = QGroupBox("Region of Interest")
        roi_layout = QVBoxLayout(roi_group)

        self.roi_x = LabeledSlider("X Offset", -1, 1, 0)
        self.roi_x.valueChanged.connect(self._on_roi_changed)
        roi_layout.addWidget(self.roi_x)

        self.roi_y = LabeledSlider("Y Offset", -1, 1, 0)
        self.roi_y.valueChanged.connect(self._on_roi_changed)
        roi_layout.addWidget(self.roi_y)

        self.roi_zoom = LabeledSlider("Zoom", 1.0, 4.0, 1.0)
        self.roi_zoom.valueChanged.connect(self._on_roi_changed)
        roi_layout.addWidget(self.roi_zoom)

        layout.addWidget(roi_group)

        layout.addStretch()

        # Set up scroll area
        scroll.setWidget(container)
        tab_layout.addWidget(scroll)

        # Initial device scan
        self._scan_devices()

        return tab

    def _create_simulator_tab(self):
        """Create the simulator controls tab."""
        tab = QWidget()
        tab_layout = QVBoxLayout(tab)
        tab_layout.setContentsMargins(0, 0, 0, 0)

        # Scroll area for simulator controls
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setSpacing(12)

        # Pattern Type
        type_group = QGroupBox("Pattern Type")
        type_layout = QVBoxLayout(type_group)

        self.pattern_type_combo = QComboBox()
        self.pattern_type_combo.addItems(['Circular Fringes', 'Linear Fringes', 'Newton Rings'])
        self.pattern_type_combo.currentIndexChanged.connect(self._on_pattern_type_changed)
        type_layout.addWidget(self.pattern_type_combo)
        layout.addWidget(type_group)

        # Fringe Controls
        fringe_group = QGroupBox("Fringe Properties")
        fringe_layout = QVBoxLayout(fringe_group)

        self.spacing_slider = LabeledSlider("Spacing", 5, 100, 30, decimals=1)
        self.spacing_slider.valueChanged.connect(
            lambda v: setattr(self.generator, 'fringe_spacing', v))
        fringe_layout.addWidget(self.spacing_slider)

        self.contrast_slider = LabeledSlider("Contrast", 0, 1, 0.8)
        self.contrast_slider.valueChanged.connect(
            lambda v: setattr(self.generator, 'contrast', v))
        fringe_layout.addWidget(self.contrast_slider)

        self.beam_width_slider = LabeledSlider("Beam Width", 0.1, 2.0, 0.8)
        self.beam_width_slider.valueChanged.connect(
            lambda v: setattr(self.generator, 'beam_width', v))
        fringe_layout.addWidget(self.beam_width_slider)

        layout.addWidget(fringe_group)

        # Alignment Controls
        align_group = QGroupBox("Alignment (Mirror Simulation)")
        align_layout = QVBoxLayout(align_group)

        self.center_x_slider = LabeledSlider("Center X", 0, 1, 0.5)
        self.center_x_slider.valueChanged.connect(
            lambda v: setattr(self.generator, 'center_x', v))
        align_layout.addWidget(self.center_x_slider)

        self.center_y_slider = LabeledSlider("Center Y", 0, 1, 0.5)
        self.center_y_slider.valueChanged.connect(
            lambda v: setattr(self.generator, 'center_y', v))
        align_layout.addWidget(self.center_y_slider)

        self.tilt_x_slider = LabeledSlider("Tilt X", -1, 1, 0)
        self.tilt_x_slider.valueChanged.connect(
            lambda v: setattr(self.generator, 'tilt_x', v))
        align_layout.addWidget(self.tilt_x_slider)

        self.tilt_y_slider = LabeledSlider("Tilt Y", -1, 1, 0)
        self.tilt_y_slider.valueChanged.connect(
            lambda v: setattr(self.generator, 'tilt_y', v))
        align_layout.addWidget(self.tilt_y_slider)

        self.defocus_slider = LabeledSlider("Defocus", -1, 1, 0)
        self.defocus_slider.valueChanged.connect(
            lambda v: setattr(self.generator, 'defocus', v))
        align_layout.addWidget(self.defocus_slider)

        layout.addWidget(align_group)

        # Noise & Phase
        extra_group = QGroupBox("Noise & Animation")
        extra_layout = QVBoxLayout(extra_group)

        self.noise_slider = LabeledSlider("Noise", 0, 1, 0)
        self.noise_slider.valueChanged.connect(
            lambda v: setattr(self.generator, 'noise_level', v))
        extra_layout.addWidget(self.noise_slider)

        self.phase_slider = LabeledSlider("Phase", 0, 6.28, 0)
        self.phase_slider.valueChanged.connect(
            lambda v: setattr(self.generator, 'phase', v))
        extra_layout.addWidget(self.phase_slider)

        # Animation controls
        anim_row = QHBoxLayout()
        self.animate_btn = QPushButton("Animate")
        self.animate_btn.setCheckable(True)
        self.animate_btn.toggled.connect(self._toggle_animation)
        anim_row.addWidget(self.animate_btn)

        self.anim_speed_slider = LabeledSlider("Speed", 0.01, 0.2, 0.05)
        self.anim_speed_slider.valueChanged.connect(
            lambda v: setattr(self, 'animation_speed', v))
        anim_row.addWidget(self.anim_speed_slider)
        extra_layout.addLayout(anim_row)

        layout.addWidget(extra_group)

        # Quick Presets for simulator
        presets_group = QGroupBox("Quick Presets")
        presets_layout = QVBoxLayout(presets_group)

        row1 = QHBoxLayout()
        btn_aligned = QPushButton("Aligned")
        btn_aligned.clicked.connect(self._preset_aligned)
        row1.addWidget(btn_aligned)

        btn_misaligned = QPushButton("Misaligned")
        btn_misaligned.clicked.connect(self._preset_misaligned)
        row1.addWidget(btn_misaligned)
        presets_layout.addLayout(row1)

        row2 = QHBoxLayout()
        btn_tilted = QPushButton("Tilted")
        btn_tilted.clicked.connect(self._preset_tilted)
        row2.addWidget(btn_tilted)

        btn_noisy = QPushButton("Noisy")
        btn_noisy.clicked.connect(self._preset_noisy)
        row2.addWidget(btn_noisy)
        presets_layout.addLayout(row2)

        layout.addWidget(presets_group)
        layout.addStretch()

        # Set up scroll area
        scroll.setWidget(container)
        tab_layout.addWidget(scroll)

        return tab

    def _create_analysis_tab(self):
        """Create the analysis controls tab."""
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setSpacing(12)

        # Line extraction settings
        line_group = QGroupBox("Line Extraction")
        line_group_layout = QVBoxLayout(line_group)

        self.line_pos_slider = LabeledSlider("Line Position", 0, 1, 0.5)
        self.line_pos_slider.valueChanged.connect(self._on_line_position_changed)
        line_group_layout.addWidget(self.line_pos_slider)

        self.show_line_check = QCheckBox("Show extraction line")
        self.show_line_check.setChecked(True)
        self.show_line_check.toggled.connect(
            lambda v: self.pattern_display.set_show_line(v))
        line_group_layout.addWidget(self.show_line_check)

        layout.addWidget(line_group)

        # FFT settings
        fft_group = QGroupBox("FFT Settings")
        fft_layout = QVBoxLayout(fft_group)

        fft_size_row = QHBoxLayout()
        fft_size_row.addWidget(QLabel("FFT Size:"))
        self.fft_size_combo = QComboBox()
        self.fft_size_combo.addItems(['256', '512', '1024', '2048'])
        self.fft_size_combo.setCurrentText('512')
        self.fft_size_combo.currentTextChanged.connect(
            lambda v: self.analyzer.set_fft_size(int(v)))
        fft_size_row.addWidget(self.fft_size_combo)
        fft_layout.addLayout(fft_size_row)

        window_row = QHBoxLayout()
        window_row.addWidget(QLabel("Window:"))
        self.window_combo = QComboBox()
        self.window_combo.addItems(['hann', 'blackman', 'hamming', 'none'])
        self.window_combo.currentTextChanged.connect(
            lambda v: self.analyzer.set_window_type(v))
        window_row.addWidget(self.window_combo)
        fft_layout.addLayout(window_row)

        self.log_scale_check = QCheckBox("Logarithmic scale")
        self.log_scale_check.setChecked(True)
        self.log_scale_check.toggled.connect(
            lambda v: self.fft_display.set_log_scale(v))
        fft_layout.addWidget(self.log_scale_check)

        # Peak detection threshold - how strong a peak must be to count as a fringe.
        # Raise this if laser speckle is registering as fringes when there are none.
        self.peak_threshold_slider = LabeledSlider("Peak Threshold", 1, 60, 10, decimals=0)
        self.peak_threshold_slider.setToolTip(
            "How strongly a peak must stand out to count as a fringe.\n"
            "Higher = stricter: ignores laser speckle/noise (fewer false fringes).\n"
            "Lower = more sensitive.\n"
            "Also controls the audio fringe-presence gate.")
        self.peak_threshold_slider.valueChanged.connect(
            lambda v: self.analyzer.set_peak_prominence(v))
        fft_layout.addWidget(self.peak_threshold_slider)

        layout.addWidget(fft_group)

        # FFT info display
        info_group = QGroupBox("Analysis Info")
        info_layout = QVBoxLayout(info_group)

        self.dominant_freq_label = QLabel("Dominant: -")
        self.dominant_freq_label.setStyleSheet("color: #6a8aaa; font-family: 'Menlo', 'Monaco', 'Courier New';")
        info_layout.addWidget(self.dominant_freq_label)

        self.centroid_label = QLabel("Centroid: -")
        self.centroid_label.setStyleSheet("color: #6a8aaa; font-family: 'Menlo', 'Monaco', 'Courier New';")
        info_layout.addWidget(self.centroid_label)

        self.spacing_label = QLabel("Spacing: - px")
        self.spacing_label.setStyleSheet("color: #8aaa6a; font-family: 'Menlo', 'Monaco', 'Courier New';")
        self.spacing_label.setToolTip("Measured fringe spacing in pixels.\n"
                                      "Used for pitch tracking when 'Pitch Follows Spacing' is enabled.")
        info_layout.addWidget(self.spacing_label)

        self.contrast_label = QLabel("Contrast: -")
        self.contrast_label.setStyleSheet("color: #aa8a6a; font-family: 'Menlo', 'Monaco', 'Courier New';")
        self.contrast_label.setToolTip("Fringe visibility/contrast (0-1).\n"
                                       "Used for brightness when 'Contrast → Brightness' is enabled.")
        info_layout.addWidget(self.contrast_label)

        layout.addWidget(info_group)

        layout.addStretch()
        return tab

    def _create_sonification_tab(self):
        """Create the sonification controls tab."""
        tab = QWidget()
        tab_layout = QVBoxLayout(tab)
        tab_layout.setContentsMargins(0, 0, 0, 0)

        # Single scroll area for entire tab
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setStyleSheet("""
            QScrollArea { border: none; background: transparent; }
            QScrollArea > QWidget > QWidget { background: transparent; }
        """)

        # Container for all content
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setSpacing(8)
        layout.setContentsMargins(8, 8, 8, 8)

        # Audio control
        audio_group = QGroupBox("Audio Output")
        audio_layout = QVBoxLayout(audio_group)

        # Audio device selection
        device_row = QHBoxLayout()
        device_row.addWidget(QLabel("Device:"))
        self.audio_device_combo = QComboBox()
        self.audio_device_combo.setToolTip("Select audio output device")
        self.audio_device_combo.currentIndexChanged.connect(self._on_audio_device_changed)
        device_row.addWidget(self.audio_device_combo, stretch=1)
        self.audio_scan_btn = QPushButton("Scan")
        self.audio_scan_btn.setToolTip("Scan for audio devices")
        self.audio_scan_btn.clicked.connect(self._scan_audio_devices)
        device_row.addWidget(self.audio_scan_btn)
        audio_layout.addLayout(device_row)

        # Populate audio devices
        self._scan_audio_devices()

        # Start/Stop button
        self.audio_btn = QPushButton("Start Audio")
        self.audio_btn.setCheckable(True)
        self.audio_btn.setStyleSheet("""
            QPushButton { padding: 10px; font-weight: bold; }
            QPushButton:checked { background-color: #4a7a4a; }
        """)
        self.audio_btn.toggled.connect(self._toggle_audio)
        audio_layout.addWidget(self.audio_btn)

        # Audio stats display
        self.audio_stats_label = QLabel("Audio: stopped")
        self.audio_stats_label.setStyleSheet("color: #888; font-family: monospace; font-size: 11px;")
        audio_layout.addWidget(self.audio_stats_label)

        # Fringe gate envelope - how fast the volume responds to fringe presence.
        self.gate_attack_slider = LabeledSlider("Gate Attack (ms)", 20, 3000, 850, decimals=0)
        self.gate_attack_slider.setToolTip(
            "How fast the volume rises when fringes appear.\n"
            "Low = brief fringe pulses snap up to full volume (loud pulsing).\n"
            "High = slow swell in.")
        self.gate_attack_slider.valueChanged.connect(
            lambda v: self.audio_engine.set_gate_attack_ms(v))
        audio_layout.addWidget(self.gate_attack_slider)

        self.gate_release_slider = LabeledSlider("Gate Release (ms)", 20, 2000, 150, decimals=0)
        self.gate_release_slider.setToolTip(
            "How fast the volume falls when fringes vanish.\n"
            "Low = tight, snappy gating/pulsing.\n"
            "High = gentle fade out.")
        self.gate_release_slider.valueChanged.connect(
            lambda v: self.audio_engine.set_gate_release_ms(v))
        audio_layout.addWidget(self.gate_release_slider)

        self.gate_sensitivity_slider = LabeledSlider("Gate Sensitivity", 0.0, 1.0, 0.45, decimals=2)
        self.gate_sensitivity_slider.setToolTip(
            "How easily fringe contrast reaches full volume.\n"
            "Higher = louder: full volume at fainter fringes.\n"
            "Lower = only the clearest fringes reach full volume.")
        self.gate_sensitivity_slider.valueChanged.connect(
            lambda v: self.audio_engine.set_gate_sensitivity(v))
        audio_layout.addWidget(self.gate_sensitivity_slider)

        # Apply the slider defaults to the engine so they match from the start.
        self.audio_engine.set_gate_attack_ms(self.gate_attack_slider.value())
        self.audio_engine.set_gate_release_ms(self.gate_release_slider.value())
        self.audio_engine.set_gate_sensitivity(self.gate_sensitivity_slider.value())

        layout.addWidget(audio_group)

        # Mixer widget
        mixer_group = QGroupBox("Channel Mixer")
        mixer_layout = QVBoxLayout(mixer_group)

        self.mixer_widget = MixerWidget()
        self.mixer_widget.levelChanged.connect(self._on_mixer_level_changed)
        self.mixer_widget.muteChanged.connect(self._on_mixer_mute_changed)
        self.mixer_widget.soloChanged.connect(self._on_mixer_solo_changed)
        self.mixer_widget.masterChanged.connect(self._on_master_changed)

        # Set initial levels from mixer
        for name, level in self.mixer.levels.items():
            self.mixer_widget.set_channel_level(name, level)

        mixer_layout.addWidget(self.mixer_widget)
        layout.addWidget(mixer_group)

        # Presets group
        presets_group = QGroupBox("Audio Presets")
        presets_layout = QVBoxLayout(presets_group)

        # 8 preset buttons in a row (MIDI-mappable)
        preset_btn_row = QHBoxLayout()
        preset_btn_row.setSpacing(6)
        self.preset_buttons = []
        for i in range(8):
            btn = MidiButton(str(i + 1))
            btn.setMinimumWidth(32)
            btn.setMinimumHeight(28)
            btn.setCheckable(False)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda checked, idx=i: self._on_preset_clicked(idx))
            self.preset_buttons.append(btn)
            preset_btn_row.addWidget(btn)
        presets_layout.addLayout(preset_btn_row)

        # Direct Mode: one-click "honest sonification" routing. Foregrounds the
        # engines tied most directly to the fringes (additive + waveform), maps
        # spacing->pitch and contrast->brightness, and arms the fringe gate.
        self.direct_mode_btn = QPushButton("Direct Mode")
        self.direct_mode_btn.setToolTip(
            "Honest sonification routing for performance:\n"
            "- Foregrounds the direct engines (additive + waveform)\n"
            "- Fringe spacing -> pitch, fringe contrast -> brightness\n"
            "- Pulls back FM/motion (set their faders up for extra colour)\n"
            "- Arms the fringe gate (no fringes = silence)")
        self.direct_mode_btn.setStyleSheet(
            "QPushButton { background-color: #3a6a4a; color: white; font-weight: bold; }")
        self.direct_mode_btn.clicked.connect(self._apply_direct_mode)
        presets_layout.addWidget(self.direct_mode_btn)

        # Save mode toggle and transition time
        preset_controls_row = QHBoxLayout()

        self.preset_save_mode_btn = QPushButton("Save Mode")
        self.preset_save_mode_btn.setCheckable(True)
        self.preset_save_mode_btn.setToolTip("Toggle save mode to store current settings.\n"
                                             "When active, clicking a preset slot saves to it.\n"
                                             "Automatically turns off after saving.")
        self.preset_save_mode_btn.setStyleSheet("""
            QPushButton:checked { background-color: #a54a4a; color: white; }
        """)
        self.preset_save_mode_btn.toggled.connect(self._on_preset_save_mode_toggled)
        preset_controls_row.addWidget(self.preset_save_mode_btn)

        transition_label = QLabel("Transition:")
        preset_controls_row.addWidget(transition_label)
        self.preset_transition_spin = QDoubleSpinBox()
        self.preset_transition_spin.setRange(0, 10)
        self.preset_transition_spin.setValue(1.0)
        self.preset_transition_spin.setSingleStep(0.1)
        self.preset_transition_spin.setDecimals(1)
        self.preset_transition_spin.setSuffix(" s")
        self.preset_transition_spin.setFixedWidth(70)
        self.preset_transition_spin.setToolTip("Transition time in seconds.\n"
                                               "0 = instant preset change\n"
                                               "Higher = smooth morph between presets")
        self.preset_transition_spin.valueChanged.connect(
            lambda v: setattr(self.preset_manager, 'transition_time', v))
        preset_controls_row.addWidget(self.preset_transition_spin)

        preset_controls_row.addStretch()

        self.preset_clear_all_btn = QPushButton("Clear All")
        self.preset_clear_all_btn.setToolTip("Delete all saved presets.")
        self.preset_clear_all_btn.clicked.connect(self._on_clear_all_presets)
        preset_controls_row.addWidget(self.preset_clear_all_btn)

        presets_layout.addLayout(preset_controls_row)
        layout.addWidget(presets_group)

        # Update preset button styles
        self._update_preset_buttons()

        # === Global Tuning ===
        tuning_group = QGroupBox("Global Tuning")
        tuning_layout = QVBoxLayout(tuning_group)

        # Global fundamental frequency
        self.global_fundamental = LabeledSlider("Fundamental", 20, 500, 110, decimals=1)
        self.global_fundamental.setToolTip(
            "Master pitch reference for synchronized synths.\n"
            "110 Hz = A2, 220 Hz = A3, 440 Hz = A4\n"
            "Synths with 'Sync' enabled will lock to this frequency.")
        self.global_fundamental.valueChanged.connect(self._on_fundamental_changed)
        tuning_layout.addWidget(self.global_fundamental)

        # Sync controls for each synth
        sync_label = QLabel("Sync to Fundamental:")
        sync_label.setStyleSheet("color: #888; font-size: 11px; margin-top: 4px;")
        tuning_layout.addWidget(sync_label)

        # Sync controls laid out in an aligned grid so columns line up and the
        # octave slider gets generous room; detune sits in its own column on the right.
        # Columns: 0 checkbox | 1 "Oct:" | 2 octave slider (stretches) | 3 "Detune:" | 4 detune slider
        sync_grid = QGridLayout()
        sync_grid.setHorizontalSpacing(8)
        sync_grid.setVerticalSpacing(4)
        # Both slider columns stretch evenly so neither gets cramped.
        sync_grid.setColumnStretch(2, 1)  # octave slider column
        sync_grid.setColumnStretch(4, 1)  # detune slider column

        def _make_sync_row(grid_row, name, tip):
            check = MidiCheckBox(name)
            check.setToolTip(tip)
            check.toggled.connect(self._on_tuning_sync_changed)
            oct_label = QLabel("Oct:")
            octave = LabeledSlider("", -3, 3, 0, decimals=0, show_label=False, show_value=True)
            octave.setToolTip("Octave offset from fundamental (drag with mouse or MIDI-map).")
            octave.setMinimumWidth(90)
            # Octave value is only 1-2 chars (-3..3); keep its readout tight so the
            # number hugs the slider instead of leaving a wide gap.
            octave.value_label.setMinimumWidth(20)
            octave.setCompanionLabel(oct_label)  # "Oct:" turns blue when mapped
            octave.valueChanged.connect(self._on_tuning_sync_changed)
            det_label = QLabel("Detune:")
            detune = LabeledSlider("", -100, 100, 0, decimals=0, show_label=False, show_value=True)
            detune.setToolTip("Fine detune in cents (-100 to +100).\n±100 cents = ±1 semitone.")
            detune.setMinimumWidth(120)
            detune.setCompanionLabel(det_label)  # "Detune:" turns blue when mapped
            detune.valueChanged.connect(self._on_tuning_sync_changed)
            sync_grid.addWidget(check, grid_row, 0)
            sync_grid.addWidget(oct_label, grid_row, 1)
            sync_grid.addWidget(octave, grid_row, 2)
            sync_grid.addWidget(det_label, grid_row, 3)
            sync_grid.addWidget(detune, grid_row, 4)
            return check, oct_label, octave, det_label, detune

        (self.add_sync_check, self.add_sync_oct_label, self.add_sync_octave,
         self.add_sync_detune_label, self.add_sync_detune) = _make_sync_row(
            0, "Additive", "Lock Additive synth to harmonic mode based on global fundamental.")
        (self.wave_sync_check, self.wave_sync_oct_label, self.wave_sync_octave,
         self.wave_sync_detune_label, self.wave_sync_detune) = _make_sync_row(
            1, "Waveform", "Lock Waveform synth frequency to global fundamental.")
        (self.fm_sync_check, self.fm_sync_oct_label, self.fm_sync_octave,
         self.fm_sync_detune_label, self.fm_sync_detune) = _make_sync_row(
            2, "FM", "Lock FM carrier frequency to global fundamental.")
        (self.motion_sync_check, self.motion_sync_oct_label, self.motion_sync_octave,
         self.motion_sync_detune_label, self.motion_sync_detune) = _make_sync_row(
            3, "Motion", "Lock Motion pulse pitch to global fundamental.")

        tuning_layout.addLayout(sync_grid)

        layout.addWidget(tuning_group)

        # === Synthesis Parameters (no nested scroll) ===
        params_label = QLabel("Synthesis Parameters")
        params_label.setStyleSheet("font-weight: bold; font-size: 13px; margin-top: 8px;")
        layout.addWidget(params_label)

        # === Additive Synthesis (ADD) ===
        add_label = QLabel("Additive Synthesis")
        add_label.setStyleSheet("color: #6a9fd4; font-weight: bold; font-size: 12px;")
        add_label.setToolTip("Maps FFT frequency bins to a bank of oscillators.\n"
                            "Direct physics-based sonification: each spatial\n"
                            "frequency in the pattern becomes an audio frequency.")
        layout.addWidget(add_label)

        self.add_freq_min = LabeledSlider("Min Freq", 20, 200, 50, decimals=0)
        self.add_freq_min.setToolTip("Lowest audio frequency in the oscillator bank (Hz).\n"
                                     "Lower = deeper bass tones.\n"
                                     "Note: Moving this slider disables sync if enabled.")
        self.add_freq_min.valueChanged.connect(self._on_add_freq_changed)
        layout.addWidget(self.add_freq_min)

        self.add_freq_max = LabeledSlider("Max Freq", 500, 8000, 5000, decimals=0)
        self.add_freq_max.setToolTip("Highest audio frequency in the oscillator bank (Hz).\n"
                                     "Higher = brighter, more detailed high frequencies.\n"
                                     "Note: Moving this slider disables sync if enabled.")
        self.add_freq_max.valueChanged.connect(self._on_add_freq_changed)
        layout.addWidget(self.add_freq_max)

        self.add_brightness = LabeledSlider("Brightness", 0, 1, 1.0)
        self.add_brightness.setToolTip("Attenuates high frequencies.\n"
                                       "0 = dark/muffled, 1 = bright/full spectrum.")
        self.add_brightness.valueChanged.connect(
            lambda v: self.mixer.get_synth('additive').set_brightness(v))
        layout.addWidget(self.add_brightness)

        self.add_tilt = LabeledSlider("Tilt", -1, 1, 0)
        self.add_tilt.setToolTip("Spectral balance tilt like a DJ EQ.\n"
                                 "-1 = boost lows/cut highs\n"
                                 " 0 = neutral\n"
                                 "+1 = boost highs/cut lows")
        self.add_tilt.valueChanged.connect(
            lambda v: self.mixer.get_synth('additive').set_tilt(v))
        layout.addWidget(self.add_tilt)

        # Sub-oscillator row
        sub_row = QHBoxLayout()
        self.add_sub_level = LabeledSlider("Sub", 0, 1, 0, decimals=2)
        self.add_sub_level.setToolTip("Sub-oscillator level for warmth/body.\n"
                                      "Adds a sine wave below the fundamental.")
        self.add_sub_level.valueChanged.connect(
            lambda v: self.mixer.get_synth('additive').set_sub_level(v))
        sub_row.addWidget(self.add_sub_level)

        sub_oct_label = QLabel("Oct:")
        sub_row.addWidget(sub_oct_label)
        self.add_sub_octave = QComboBox()
        self.add_sub_octave.addItems(['-1', '-2'])
        self.add_sub_octave.setToolTip("Sub-oscillator octave.\n-1 = one octave below\n-2 = two octaves below")
        self.add_sub_octave.currentTextChanged.connect(
            lambda v: self.mixer.get_synth('additive').set_sub_octave(int(v)))
        self.add_sub_octave.setFixedWidth(50)
        sub_row.addWidget(self.add_sub_octave)
        layout.addLayout(sub_row)

        self.add_smoothing = LabeledSlider("Smoothing", 0.01, 1, 0.3)
        self.add_smoothing.setToolTip("How quickly amplitudes respond to FFT changes.\n"
                                      "Low = slow/pad-like, smooth evolving tones\n"
                                      "High = fast/percussive, responsive to changes")
        self.add_smoothing.valueChanged.connect(
            lambda v: self.mixer.get_synth('additive').set_smoothing(v))
        layout.addWidget(self.add_smoothing)

        self.add_spread = LabeledSlider("Spread", 0, 1, 0)
        self.add_spread.setToolTip("Random detuning for chorus/ensemble effect.\n"
                                   "0 = all oscillators in tune (unison)\n"
                                   "1 = maximum detuning (thick chorus)")
        self.add_spread.valueChanged.connect(
            lambda v: self.mixer.get_synth('additive').set_spread(v))
        layout.addWidget(self.add_spread)

        # Waveform dropdown for additive
        add_wave_row = QHBoxLayout()
        add_wave_label = QLabel("Waveform:")
        add_wave_label.setToolTip("Shape of each oscillator.\n"
                                  "Sine = pure, smooth\n"
                                  "Triangle = soft harmonics\n"
                                  "Saw = bright, buzzy\n"
                                  "Square = hollow, reedy")
        add_wave_row.addWidget(add_wave_label)
        self.add_waveform = QComboBox()
        self.add_waveform.addItems(['sine', 'triangle', 'saw', 'square'])
        self.add_waveform.currentTextChanged.connect(
            lambda v: self.mixer.get_synth('additive').set_waveform(v))
        add_wave_row.addWidget(self.add_waveform)
        add_wave_row.addStretch()
        layout.addLayout(add_wave_row)

        # Harmonic mode
        self.add_harmonic = MidiCheckBox("Harmonic Mode")
        self.add_harmonic.setToolTip("Lock oscillators to harmonic series.\n"
                                     "Creates pitched, musical tones instead of\n"
                                     "noise-like textures from arbitrary frequencies.")
        self.add_harmonic.toggled.connect(self._on_add_harmonic_changed)
        layout.addWidget(self.add_harmonic)

        self.add_fundamental = LabeledSlider("Fundamental", 50, 400, 110, decimals=0)
        self.add_fundamental.setToolTip("Base frequency when in Harmonic Mode (Hz).\n"
                                        "All oscillators become multiples of this pitch.\n"
                                        "110 Hz = A2, a good starting point.")
        self.add_fundamental.valueChanged.connect(self._on_add_fundamental_changed)
        layout.addWidget(self.add_fundamental)

        # Intuitive mapping checkboxes (on same row with spacing)
        add_intuitive_row = QHBoxLayout()
        add_intuitive_row.setSpacing(20)  # Gap between checkboxes

        self.add_pitch_spacing = MidiCheckBox("Spacing → Pitch")
        self.add_pitch_spacing.setMidiParamId("add_pitch_spacing")
        self.add_pitch_spacing.setToolTip("INTUITIVE MODE: Fringe spacing controls pitch.\n"
                                          "Narrow fringes = high pitch\n"
                                          "Wide fringes = low pitch\n"
                                          "Adjust mirror tilt and hear pitch change!")
        self.add_pitch_spacing.toggled.connect(
            lambda v: self.mixer.get_synth('additive').set_pitch_follows_spacing(v))
        self.add_pitch_spacing.toggled.connect(self._on_pitch_spacing_changed)
        add_intuitive_row.addWidget(self.add_pitch_spacing)

        self.add_contrast_brightness = MidiCheckBox("Contrast → Bright")
        self.add_contrast_brightness.setMidiParamId("add_contrast_brightness")
        self.add_contrast_brightness.setToolTip("INTUITIVE MODE: Fringe visibility controls brightness.\n"
                                                 "High contrast (clear fringes) = bright sound\n"
                                                 "Low contrast (washed out) = muffled sound")
        self.add_contrast_brightness.toggled.connect(
            lambda v: self.mixer.get_synth('additive').set_contrast_to_brightness(v))
        self.add_contrast_brightness.toggled.connect(self._on_contrast_brightness_changed)
        add_intuitive_row.addWidget(self.add_contrast_brightness)

        self.add_spacing_timbre = MidiCheckBox("Spacing → Timbre")
        self.add_spacing_timbre.setMidiParamId("add_spacing_timbre")
        self.add_spacing_timbre.setToolTip("STABLE MODE: Fringe spacing controls brightness, not pitch.\n"
                                           "Narrow fringes = bright/sharp sound\n"
                                           "Wide fringes = dark/smooth sound\n"
                                           "Hear the spacing move without the pitch wandering.")
        self.add_spacing_timbre.toggled.connect(
            lambda v: self.mixer.get_synth('additive').set_spacing_to_brightness(v))
        self.add_spacing_timbre.toggled.connect(self._on_spacing_timbre_changed)
        add_intuitive_row.addWidget(self.add_spacing_timbre)

        add_intuitive_row.addStretch()
        layout.addLayout(add_intuitive_row)

        # Pitch range for Spacing → Pitch mode
        pitch_range_row = QHBoxLayout()
        pitch_range_row.setContentsMargins(20, 0, 0, 0)  # Indent to show it's related
        self.add_pitch_range_label = QLabel("Pitch Range:")
        self.add_pitch_range_label.setStyleSheet("color: #888; font-size: 11px;")
        pitch_range_row.addWidget(self.add_pitch_range_label)
        self.add_pitch_min = LabeledSlider("Min", 20, 220, 55, decimals=0)
        self.add_pitch_min.setToolTip("Lowest pitch (Hz) for wide fringes.\nDefault: 55 Hz (A1)")
        self.add_pitch_min.setFixedWidth(140)
        self.add_pitch_min.valueChanged.connect(
            lambda v: self.mixer.get_synth('additive').set_pitch_range(v, self.add_pitch_max.value()))
        self.add_pitch_min.setEnabled(False)  # Disabled until Spacing→Pitch is on
        pitch_range_row.addWidget(self.add_pitch_min)
        self.add_pitch_max = LabeledSlider("Max", 110, 880, 440, decimals=0)
        self.add_pitch_max.setToolTip("Highest pitch (Hz) for narrow fringes.\nDefault: 440 Hz (A4)")
        self.add_pitch_max.setFixedWidth(140)
        self.add_pitch_max.valueChanged.connect(
            lambda v: self.mixer.get_synth('additive').set_pitch_range(self.add_pitch_min.value(), v))
        self.add_pitch_max.setEnabled(False)  # Disabled until Spacing→Pitch is on
        pitch_range_row.addWidget(self.add_pitch_max)
        pitch_range_row.addStretch()
        layout.addLayout(pitch_range_row)

        # Separator
        layout.addSpacing(8)

        # === Waveform Synthesis (WAVE) - moved up to match mixer order ===
        wave_label = QLabel("Waveform Synthesis")
        wave_label.setStyleSheet("color: #7dba7d; font-weight: bold; font-size: 12px;")
        wave_label.setToolTip("Uses the line profile directly as a wavetable.\n"
                              "What you see IS what you hear - the visual\n"
                              "interference pattern becomes the audio waveform.")
        layout.addWidget(wave_label)

        self.wave_octave = LabeledSlider("Octave", -2, 2, 0, decimals=0)
        self.wave_octave.setToolTip("Pitch shift in octaves.\n"
                                    "-2 = two octaves down (very low)\n"
                                    "+2 = two octaves up (high)")
        self.wave_octave.valueChanged.connect(
            lambda v: self.mixer.get_synth('waveform').set_octave(int(v)))
        layout.addWidget(self.wave_octave)

        self.wave_brightness = LabeledSlider("Brightness", 0, 1, 1.0)
        self.wave_brightness.setToolTip("Low-pass filter on the output.\n"
                                        "0 = dark/muffled (cuts highs)\n"
                                        "1 = bright/full (no filtering)")
        self.wave_brightness.valueChanged.connect(
            lambda v: self.mixer.get_synth('waveform').set_brightness(v))
        layout.addWidget(self.wave_brightness)

        self.wave_smoothing = LabeledSlider("Smoothing", 0, 1, 0)
        self.wave_smoothing.setToolTip("Pre-filters the wavetable before playback.\n"
                                       "0 = raw/detailed waveform\n"
                                       "1 = heavily smoothed, removes sharp edges")
        self.wave_smoothing.valueChanged.connect(
            lambda v: self.mixer.get_synth('waveform').set_smoothing(v))
        layout.addWidget(self.wave_smoothing)

        self.wave_cycles = LabeledSlider("Cycles", 0.5, 4, 1.0, decimals=1)
        self.wave_cycles.setToolTip("How many times to scan through the wavetable per period.\n"
                                    "1.0 = one scan per period (fundamental)\n"
                                    "2.0 = two scans per period (octave up)\n"
                                    "Creates harmonic content from the shape.")
        self.wave_cycles.valueChanged.connect(
            lambda v: self.mixer.get_synth('waveform').set_harmonics(v))
        layout.addWidget(self.wave_cycles)

        self.wave_morph_rate = LabeledSlider("Morph Rate", 0.01, 1.0, 0.1, decimals=2)
        self.wave_morph_rate.setToolTip("How quickly the wavetable adapts to new patterns.\n"
                                        "Low = slow morphing, smooth transitions\n"
                                        "High = fast response, follows pattern closely")
        self.wave_morph_rate.valueChanged.connect(
            lambda v: self.mixer.get_synth('waveform').set_morph_rate(v))
        layout.addWidget(self.wave_morph_rate)

        self.wave_sub_level = LabeledSlider("Sub Level", 0, 1, 0)
        self.wave_sub_level.setToolTip("Sub-oscillator level for warmth/body.\n"
                                       "Adds a pure sine one octave below.\n"
                                       "0 = off, 1 = full sub level")
        self.wave_sub_level.valueChanged.connect(
            lambda v: self.mixer.get_synth('waveform').set_sub_level(v))
        layout.addWidget(self.wave_sub_level)

        self.wave_spread = LabeledSlider("Spread", 0, 1, 0)
        self.wave_spread.setToolTip("Unison detune for thickness.\n"
                                    "Multiple slightly detuned voices.\n"
                                    "0 = single voice, 1 = wide chorus")
        self.wave_spread.valueChanged.connect(
            lambda v: self.mixer.get_synth('waveform').set_spread(v))
        layout.addWidget(self.wave_spread)

        self.wave_fold = LabeledSlider("Wave Fold", 0, 1, 0)
        self.wave_fold.setToolTip("Wave folding for harmonic richness.\n"
                                  "0 = pure waveform (what you see)\n"
                                  "Higher = adds harmonics via folding")
        self.wave_fold.valueChanged.connect(
            lambda v: self.mixer.get_synth('waveform').set_fold_amount(v))
        layout.addWidget(self.wave_fold)

        # Separator
        layout.addSpacing(8)

        # === FM Synthesis (FM) ===
        fm_label = QLabel("FM Synthesis")
        fm_label.setStyleSheet("color: #d4a76a; font-weight: bold; font-size: 12px;")
        fm_label.setToolTip("Pattern chaos drives modulation depth.\n"
                            "Clean fringes = pure tones\n"
                            "Messy patterns = rich, complex harmonics\n"
                            "Classic FM synthesis responsive to pattern quality.")
        layout.addWidget(fm_label)

        self.fm_carrier = LabeledSlider("Carrier Freq", 50, 500, 220, decimals=0)
        self.fm_carrier.setToolTip("Base pitch of the FM sound (Hz).\n"
                                   "220 Hz = A3, a good middle ground.")
        self.fm_carrier.valueChanged.connect(self._on_fm_carrier_changed)
        layout.addWidget(self.fm_carrier)

        self.fm_ratio = LabeledSlider("Mod Ratio", 0.5, 5, 2.0, decimals=1)
        self.fm_ratio.setToolTip("Modulator frequency = Carrier × Ratio.\n"
                                 "Integer ratios (1, 2, 3...) = harmonic timbres\n"
                                 "Non-integer ratios = bell-like, metallic sounds")
        self.fm_ratio.valueChanged.connect(
            lambda v: self.mixer.get_synth('fm').set_mod_ratio(v))
        layout.addWidget(self.fm_ratio)

        self.fm_depth = LabeledSlider("Max Depth", 0, 40, 10, decimals=0)
        self.fm_depth.setToolTip("Maximum modulation index (depth).\n"
                                 "Higher = more harmonics when pattern is chaotic.\n"
                                 "0-10 = subtle timbral changes\n"
                                 "10-25 = rich harmonics\n"
                                 "25-40 = extreme, aggressive sounds")
        self.fm_depth.valueChanged.connect(
            lambda v: self.mixer.get_synth('fm').set_max_mod_index(v))
        layout.addWidget(self.fm_depth)

        self.fm_feedback = LabeledSlider("Feedback", 0, 1, 0)
        self.fm_feedback.setToolTip("Modulator self-modulation.\n"
                                    "0 = clean FM\n"
                                    "Higher = increasingly complex, noisy textures")
        self.fm_feedback.valueChanged.connect(
            lambda v: self.mixer.get_synth('fm').set_feedback(v))
        layout.addWidget(self.fm_feedback)

        self.fm_chaos = LabeledSlider("Chaos Response", 0, 1, 0.2)
        self.fm_chaos.setToolTip("How quickly FM responds to pattern changes.\n"
                                 "Low = sluggish, smooth modulation\n"
                                 "High = twitchy, immediate response")
        self.fm_chaos.valueChanged.connect(
            lambda v: self.mixer.get_synth('fm').set_chaos_response(v))
        layout.addWidget(self.fm_chaos)

        # Modulator waveform dropdown
        fm_mod_wave_row = QHBoxLayout()
        fm_mod_label = QLabel("Mod Wave:")
        fm_mod_label.setToolTip("Modulator oscillator waveform.\n"
                                "Sine = classic FM sound\n"
                                "Other shapes = harsher, more complex spectra")
        fm_mod_wave_row.addWidget(fm_mod_label)
        self.fm_mod_waveform = QComboBox()
        self.fm_mod_waveform.addItems(['sine', 'triangle', 'saw', 'square'])
        self.fm_mod_waveform.currentTextChanged.connect(
            lambda v: self.mixer.get_synth('fm').set_mod_waveform(v))
        fm_mod_wave_row.addWidget(self.fm_mod_waveform)
        fm_mod_wave_row.addStretch()
        layout.addLayout(fm_mod_wave_row)

        # Carrier waveform dropdown
        fm_car_wave_row = QHBoxLayout()
        fm_car_label = QLabel("Carrier Wave:")
        fm_car_label.setToolTip("Carrier oscillator waveform.\n"
                                "Sine = classic FM\n"
                                "Other shapes add their own harmonics")
        fm_car_wave_row.addWidget(fm_car_label)
        self.fm_carrier_waveform = QComboBox()
        self.fm_carrier_waveform.addItems(['sine', 'triangle', 'saw', 'square'])
        self.fm_carrier_waveform.currentTextChanged.connect(
            lambda v: self.mixer.get_synth('fm').set_carrier_waveform(v))
        fm_car_wave_row.addWidget(self.fm_carrier_waveform)
        fm_car_wave_row.addStretch()
        layout.addLayout(fm_car_wave_row)

        # Second operator section
        self.fm_op2_enabled = MidiCheckBox("Enable Operator 2")
        self.fm_op2_enabled.setChecked(True)  # Enabled by default - control with amount slider
        self.fm_op2_enabled.setToolTip("Add a second modulator (3-operator FM).\n"
                                       "Op2 modulates Op1, which modulates carrier.\n"
                                       "Creates more complex, evolving timbres.")
        self.fm_op2_enabled.toggled.connect(
            lambda v: self.mixer.get_synth('fm').set_op2_enabled(v))
        layout.addWidget(self.fm_op2_enabled)

        self.fm_op2_ratio = LabeledSlider("Op2 Ratio", 0.5, 8, 3.0, decimals=1)
        self.fm_op2_ratio.setToolTip("Second operator frequency ratio.\n"
                                     "Op2 freq = Carrier × Ratio")
        self.fm_op2_ratio.valueChanged.connect(
            lambda v: self.mixer.get_synth('fm').set_op2_ratio(v))
        layout.addWidget(self.fm_op2_ratio)

        self.fm_op2_amount = LabeledSlider("Op2 Amount", 0, 1, 0.5)
        self.fm_op2_amount.setToolTip("How much Op2 modulates Op1.\n"
                                      "Higher = more complex modulation")
        self.fm_op2_amount.valueChanged.connect(
            lambda v: self.mixer.get_synth('fm').set_op2_amount(v))
        layout.addWidget(self.fm_op2_amount)

        # Intuitive mapping: pitch follows spacing
        self.fm_pitch_spacing = MidiCheckBox("Spacing → Pitch")
        self.fm_pitch_spacing.setMidiParamId("fm_pitch_spacing")
        self.fm_pitch_spacing.setToolTip("INTUITIVE MODE: Fringe spacing controls carrier pitch.\n"
                                         "Narrow fringes = high pitch\n"
                                         "Wide fringes = low pitch\n"
                                         "Chaos still controls FM depth/complexity!")
        self.fm_pitch_spacing.toggled.connect(
            lambda v: self.mixer.get_synth('fm').set_pitch_follows_spacing(v))
        self.fm_pitch_spacing.toggled.connect(self._on_fm_pitch_spacing_changed)
        layout.addWidget(self.fm_pitch_spacing)

        # Fringe-driven FM modulation controls
        fringe_label = QLabel("Fringe → FM Depth")
        fringe_label.setStyleSheet("color: #888; font-size: 10px; margin-top: 4px;")
        layout.addWidget(fringe_label)

        self.fm_contrast_mod = MidiCheckBox("Contrast → Mod Index")
        self.fm_contrast_mod.setChecked(True)  # Enabled by default
        self.fm_contrast_mod.setMidiParamId("fm_contrast_mod")
        self.fm_contrast_mod.setToolTip("PHYSICAL LINK: Fringe contrast drives modulation.\n"
                                        "High contrast (clear fringes) = pure tone\n"
                                        "Low contrast (washed out) = rich harmonics\n"
                                        "This is the coherence-to-complexity mapping!")
        self.fm_contrast_mod.toggled.connect(
            lambda v: self.mixer.get_synth('fm').set_contrast_to_mod(v))
        layout.addWidget(self.fm_contrast_mod)

        self.fm_contrast_sens = LabeledSlider("Contrast Sensitivity", 0, 2, 1.0, decimals=2)
        self.fm_contrast_sens.setToolTip("How much fringe contrast affects FM depth.\n"
                                         "0 = no contrast response\n"
                                         "1 = normal response\n"
                                         "2 = exaggerated response")
        self.fm_contrast_sens.valueChanged.connect(
            lambda v: self.mixer.get_synth('fm').set_contrast_sensitivity(v))
        layout.addWidget(self.fm_contrast_sens)

        self.fm_chaos_boost = LabeledSlider("Chaos Boost", 0.5, 4, 1.0, decimals=1)
        self.fm_chaos_boost.setToolTip("Amplify the chaos signal for more dramatic response.\n"
                                       "1.0 = normal sensitivity\n"
                                       "Higher = more dramatic timbral changes\n"
                                       "(Real fringes often produce subtle chaos values)")
        self.fm_chaos_boost.valueChanged.connect(
            lambda v: self.mixer.get_synth('fm').set_chaos_boost(v))
        layout.addWidget(self.fm_chaos_boost)

        self.fm_spacing_ratio = MidiCheckBox("Spacing → Mod Ratio")
        self.fm_spacing_ratio.setChecked(False)
        self.fm_spacing_ratio.setMidiParamId("fm_spacing_ratio")
        self.fm_spacing_ratio.setToolTip("Fringe spacing affects harmonic content.\n"
                                         "Narrow fringes = higher mod ratio (brighter)\n"
                                         "Wide fringes = lower ratio (darker)")
        self.fm_spacing_ratio.toggled.connect(
            lambda v: self.mixer.get_synth('fm').set_spacing_to_ratio(v))
        layout.addWidget(self.fm_spacing_ratio)

        # Scrub-the-pattern timbral mappings (pitch-stable). Section header.
        fringe_timbre_label = QLabel("Fringe → FM Timbre")
        fringe_timbre_label.setStyleSheet("color: #888; font-size: 11px; margin-top: 4px;")
        layout.addWidget(fringe_timbre_label)

        self.fm_peaks_depth = MidiCheckBox("Peaks → Brightness")
        self.fm_peaks_depth.setMidiParamId("fm_peaks_depth")
        self.fm_peaks_depth.setToolTip("More fringes crossing the line = brighter/richer FM.\n"
                                       "Fewer fringes = purer tone. Pitch stays stable.")
        self.fm_peaks_depth.toggled.connect(
            lambda v: self.mixer.get_synth('fm').set_peaks_to_depth(v))
        layout.addWidget(self.fm_peaks_depth)

        self.fm_peaks_op2 = MidiCheckBox("Peaks → Op2 Amount")
        self.fm_peaks_op2.setMidiParamId("fm_peaks_op2")
        self.fm_peaks_op2.setToolTip("More fringes = more 2nd-operator complexity/sparkle.\n"
                                     "Overrides the Op2 Amount slider while enabled.")
        self.fm_peaks_op2.toggled.connect(
            lambda v: self.mixer.get_synth('fm').set_peaks_to_op2(v))
        self.fm_peaks_op2.toggled.connect(self._update_fm_override_enables)
        layout.addWidget(self.fm_peaks_op2)

        self.fm_spacing_harmonic = MidiCheckBox("Spacing → Harmonic Ratio")
        self.fm_spacing_harmonic.setMidiParamId("fm_spacing_harmonic")
        self.fm_spacing_harmonic.setToolTip("Fringe spacing snaps the mod ratio to whole numbers.\n"
                                            "Rich timbre shifts in clean musical steps as you scrub -\n"
                                            "no continuous pitch warble. Overrides Mod Ratio while on.")
        self.fm_spacing_harmonic.toggled.connect(
            lambda v: self.mixer.get_synth('fm').set_spacing_to_harmonic_ratio(v))
        self.fm_spacing_harmonic.toggled.connect(self._update_fm_override_enables)
        layout.addWidget(self.fm_spacing_harmonic)

        # Separator
        layout.addSpacing(8)

        # === Motion Detection (MOT) ===
        motion_label = QLabel("Motion Detection")
        motion_label.setStyleSheet("color: #b87dd4; font-weight: bold; font-size: 12px;")
        motion_label.setToolTip("Responds to frame-to-frame changes in the pattern.\n"
                                "Feel mirror movements and adjustments as sound.\n"
                                "Creates rhythmic pulses and tremolo from motion.")
        layout.addWidget(motion_label)

        self.motion_intensity = LabeledSlider("Intensity", 0.5, 5.0, 2.0, decimals=1)
        self.motion_intensity.setToolTip("Output volume/gain multiplier.\n"
                                         "Higher values = louder motion response.")
        self.motion_intensity.valueChanged.connect(
            lambda v: self.mixer.get_synth('motion').set_intensity(v))
        layout.addWidget(self.motion_intensity)

        self.motion_brightness = LabeledSlider("Brightness", 0, 1, 1, decimals=2)
        self.motion_brightness.setToolTip("Filter brightness.\n"
                                          "0 = dark/muffled\n"
                                          "1 = bright/full")
        self.motion_brightness.valueChanged.connect(
            lambda v: self.mixer.get_synth('motion').set_brightness(v))
        layout.addWidget(self.motion_brightness)

        self.motion_threshold = LabeledSlider("Sensitivity", 0.005, 0.1, 0.02, decimals=3)
        self.motion_threshold.setToolTip("Motion detection threshold.\n"
                                         "Lower = more sensitive, triggers on small movements\n"
                                         "Higher = only responds to large changes")
        self.motion_threshold.valueChanged.connect(
            lambda v: self.mixer.get_synth('motion').set_threshold(v))
        layout.addWidget(self.motion_threshold)

        self.motion_pitch = LabeledSlider("Pitch (Hz)", 100, 1500, 880, decimals=0)
        self.motion_pitch.setToolTip("Frequency of the pulse tone (Hz).\n"
                                     "880 Hz = A5, a clear, audible pitch.")
        self.motion_pitch.valueChanged.connect(self._on_motion_pitch_changed)
        layout.addWidget(self.motion_pitch)

        self.motion_decay = LabeledSlider("Decay", 0, 1, 0.5)
        self.motion_decay.setToolTip("How fast the pulse envelope fades.\n"
                                     "0 = very fast decay (percussive)\n"
                                     "1 = slow decay (sustained)")
        self.motion_decay.valueChanged.connect(
            lambda v: self.mixer.get_synth('motion').set_decay(v))
        layout.addWidget(self.motion_decay)

        self.motion_attack = LabeledSlider("Attack", 0, 1, 0.5)
        self.motion_attack.setToolTip("How fast the envelope rises on motion.\n"
                                      "0 = instant attack (sharp transients)\n"
                                      "1 = slow attack (soft onset)")
        self.motion_attack.valueChanged.connect(
            lambda v: self.mixer.get_synth('motion').set_attack(v))
        layout.addWidget(self.motion_attack)

        # Waveform dropdown
        waveform_row = QHBoxLayout()
        waveform_label = QLabel("Waveform:")
        waveform_label.setToolTip("Shape of the pulse oscillator.\n"
                                  "Sine = smooth, pure tone\n"
                                  "Square = hollow, prominent\n"
                                  "Saw/Triangle = buzzy/soft alternatives")
        waveform_row.addWidget(waveform_label)
        self.motion_waveform = QComboBox()
        self.motion_waveform.addItems(['sine', 'square', 'saw', 'triangle'])
        self.motion_waveform.currentTextChanged.connect(
            lambda v: self.mixer.get_synth('motion').set_waveform(v))
        waveform_row.addWidget(self.motion_waveform)
        waveform_row.addStretch()
        layout.addLayout(waveform_row)

        # Noise type dropdown
        noise_row = QHBoxLayout()
        noise_label = QLabel("Noise:")
        noise_label.setToolTip("Type of noise burst on motion.\n"
                               "White = bright, hissy (equal energy all frequencies)\n"
                               "Pink = natural (equal energy per octave)\n"
                               "Brown = deep, rumbling (low frequency emphasis)")
        noise_row.addWidget(noise_label)
        self.motion_noise = QComboBox()
        self.motion_noise.addItems(['white', 'pink', 'brown'])
        self.motion_noise.currentTextChanged.connect(
            lambda v: self.mixer.get_synth('motion').set_noise_type(v))
        noise_row.addWidget(self.motion_noise)
        noise_row.addStretch()
        layout.addLayout(noise_row)

        self.motion_mod_amount = LabeledSlider("Mod Amount", 0, 1, 0.5)
        self.motion_mod_amount.setToolTip("How much motion modulates other synths.\n"
                                          "Creates tremolo/amplitude modulation effect\n"
                                          "on Additive and FM synths based on motion.")
        self.motion_mod_amount.valueChanged.connect(
            lambda v: self.mixer.set_motion_mod_amount(v))
        layout.addWidget(self.motion_mod_amount)

        # === Global Effects ===
        layout.addSpacing(20)
        fx_label = QLabel("Global Effects")
        fx_label.setStyleSheet("font-weight: bold; font-size: 13px; color: #9090d0; margin-top: 10px;")
        fx_label.setToolTip("Master effects applied to the mixed output.\n"
                           "Adds space, depth, and movement.")
        layout.addWidget(fx_label)

        # Chorus
        chorus_header = QHBoxLayout()
        self.fx_chorus_enable = MidiCheckBox("Chorus")
        self.fx_chorus_enable.setChecked(True)
        self.fx_chorus_enable.setToolTip("Stereo chorus for width and subtle movement.")
        self.fx_chorus_enable.toggled.connect(
            lambda v: self.audio_engine.effects.chorus.set_enabled(v))
        chorus_header.addWidget(self.fx_chorus_enable)
        chorus_header.addStretch()
        layout.addLayout(chorus_header)

        self.fx_chorus_mix = LabeledSlider("Mix", 0, 1, 0.3, decimals=2)
        self.fx_chorus_mix.valueChanged.connect(
            lambda v: self.audio_engine.effects.chorus.set_mix(v))
        layout.addWidget(self.fx_chorus_mix)

        chorus_params = QHBoxLayout()
        self.fx_chorus_rate = LabeledSlider("Rate", 0.1, 3, 0.5, decimals=1)
        self.fx_chorus_rate.setToolTip("LFO speed (Hz)")
        self.fx_chorus_rate.valueChanged.connect(
            lambda v: self.audio_engine.effects.chorus.set_rate(v))
        chorus_params.addWidget(self.fx_chorus_rate)
        self.fx_chorus_depth = LabeledSlider("Depth", 0, 1, 0.3, decimals=2)
        self.fx_chorus_depth.setToolTip("Modulation depth")
        self.fx_chorus_depth.valueChanged.connect(
            lambda v: self.audio_engine.effects.chorus.set_depth(v))
        chorus_params.addWidget(self.fx_chorus_depth)
        layout.addLayout(chorus_params)

        # Delay
        delay_header = QHBoxLayout()
        self.fx_delay_enable = MidiCheckBox("Delay")
        self.fx_delay_enable.setChecked(True)
        self.fx_delay_enable.setToolTip("Echo/delay for rhythmic depth.")
        self.fx_delay_enable.toggled.connect(
            lambda v: self.audio_engine.effects.delay.set_enabled(v))
        delay_header.addWidget(self.fx_delay_enable)
        delay_header.addStretch()
        layout.addLayout(delay_header)

        self.fx_delay_mix = LabeledSlider("Mix", 0, 1, 0.3, decimals=2)
        self.fx_delay_mix.valueChanged.connect(
            lambda v: self.audio_engine.effects.delay.set_mix(v))
        layout.addWidget(self.fx_delay_mix)

        delay_params = QHBoxLayout()
        self.fx_delay_time = LabeledSlider("Time", 0.05, 1.0, 0.3, decimals=2)
        self.fx_delay_time.setToolTip("Delay time in seconds")
        self.fx_delay_time.valueChanged.connect(
            lambda v: self.audio_engine.effects.delay.set_time(v))
        delay_params.addWidget(self.fx_delay_time)
        self.fx_delay_feedback = LabeledSlider("Feedback", 0, 0.9, 0.4, decimals=2)
        self.fx_delay_feedback.setToolTip("Repeat feedback amount")
        self.fx_delay_feedback.valueChanged.connect(
            lambda v: self.audio_engine.effects.delay.set_feedback(v))
        delay_params.addWidget(self.fx_delay_feedback)
        layout.addLayout(delay_params)

        self.fx_delay_damp = LabeledSlider("Damping", 0, 1, 0.3, decimals=2)
        self.fx_delay_damp.setToolTip("High-frequency damping on repeats\n0 = bright, 1 = dark")
        self.fx_delay_damp.valueChanged.connect(
            lambda v: self.audio_engine.effects.delay.set_damping(v))
        layout.addWidget(self.fx_delay_damp)

        # Reverb
        reverb_header = QHBoxLayout()
        self.fx_reverb_enable = MidiCheckBox("Reverb")
        self.fx_reverb_enable.setChecked(True)
        self.fx_reverb_enable.setToolTip("Room reverb for space and atmosphere.")
        self.fx_reverb_enable.toggled.connect(
            lambda v: self.audio_engine.effects.reverb.set_enabled(v))
        reverb_header.addWidget(self.fx_reverb_enable)
        reverb_header.addStretch()
        layout.addLayout(reverb_header)

        self.fx_reverb_mix = LabeledSlider("Mix", 0, 1, 0.2, decimals=2)
        self.fx_reverb_mix.valueChanged.connect(
            lambda v: self.audio_engine.effects.reverb.set_mix(v))
        layout.addWidget(self.fx_reverb_mix)

        reverb_params = QHBoxLayout()
        self.fx_reverb_decay = LabeledSlider("Decay", 0, 1, 0.5, decimals=2)
        self.fx_reverb_decay.setToolTip("Room size / decay time")
        self.fx_reverb_decay.valueChanged.connect(
            lambda v: self.audio_engine.effects.reverb.set_decay(v))
        reverb_params.addWidget(self.fx_reverb_decay)
        self.fx_reverb_damp = LabeledSlider("Damping", 0, 1, 0.3, decimals=2)
        self.fx_reverb_damp.setToolTip("High-frequency absorption\n0 = bright, 1 = dark")
        self.fx_reverb_damp.valueChanged.connect(
            lambda v: self.audio_engine.effects.reverb.set_damping(v))
        reverb_params.addWidget(self.fx_reverb_damp)
        layout.addLayout(reverb_params)

        # Add stretch at bottom
        layout.addStretch()

        # Set up scroll area
        scroll.setWidget(container)
        tab_layout.addWidget(scroll)

        return tab

    # === Audio callbacks ===

    def _toggle_audio(self, checked):
        """Toggle audio output."""
        if checked:
            self.audio_engine.start()
            self.audio_btn.setText("Stop Audio")
        else:
            self.audio_engine.stop()
            self.audio_btn.setText("Start Audio")

    def _on_mixer_level_changed(self, channel, level):
        """Handle mixer level change."""
        self.mixer.set_level(channel, level)

    def _on_mixer_mute_changed(self, channel, muted):
        """Handle mixer mute change."""
        self.mixer.set_mute(channel, muted)

    def _on_mixer_solo_changed(self, channel, solo):
        """Handle mixer solo change."""
        self.mixer.set_solo(channel, solo)

    def _on_master_changed(self, level):
        """Handle master level change."""
        self.audio_engine.set_master_volume(level)

    def _scan_audio_devices(self):
        """Scan and populate audio output devices."""
        self.audio_device_combo.blockSignals(True)
        self.audio_device_combo.clear()

        try:
            devices = self.audio_engine.list_devices()
            current_device = None

            for i, device in enumerate(devices):
                # Only show output devices (max_output_channels > 0)
                if device['max_output_channels'] > 0:
                    name = device['name']
                    channels = device['max_output_channels']
                    sample_rate = int(device['default_samplerate'])
                    desc = f"{name} ({channels}ch, {sample_rate}Hz)"
                    self.audio_device_combo.addItem(desc, i)

                    # Check if this is the current default output
                    import sounddevice as sd
                    default_output = sd.default.device[1]
                    if default_output is not None and i == default_output:
                        current_device = self.audio_device_combo.count() - 1

            # Select current device
            if current_device is not None:
                self.audio_device_combo.setCurrentIndex(current_device)

        except Exception as e:
            self.audio_device_combo.addItem(f"Error: {e}", -1)

        self.audio_device_combo.blockSignals(False)

    def _on_audio_device_changed(self, index):
        """Handle audio device selection change."""
        device_id = self.audio_device_combo.currentData()
        if device_id is not None and device_id >= 0:
            self.audio_engine.set_device(device_id)
            # Update status
            device_name = self.audio_device_combo.currentText()
            print(f"Audio output device changed to: {device_name}")

    # === Tuning state helpers ===

    def _capture_tuning_state(self):
        """Capture global tuning UI state for preset storage."""
        return {
            'global_fundamental': self.global_fundamental.value(),
            'add_sync': self.add_sync_check.isChecked(),
            # *_sync_oct stores the octave offset directly (-3..3); the old
            # *_sync_octave key stored a 0..6 combo index (handled on load).
            'add_sync_oct': int(round(self.add_sync_octave.value())),
            'add_sync_detune': self.add_sync_detune.value(),
            'wave_sync': self.wave_sync_check.isChecked(),
            'wave_sync_oct': int(round(self.wave_sync_octave.value())),
            'wave_sync_detune': self.wave_sync_detune.value(),
            'fm_sync': self.fm_sync_check.isChecked(),
            'fm_sync_oct': int(round(self.fm_sync_octave.value())),
            'fm_sync_detune': self.fm_sync_detune.value(),
            'motion_sync': self.motion_sync_check.isChecked(),
            'motion_sync_oct': int(round(self.motion_sync_octave.value())),
            'motion_sync_detune': self.motion_sync_detune.value(),
        }

    def _apply_tuning_state(self, tuning):
        """Apply global tuning state from a preset."""
        if not tuning:
            return
        if 'global_fundamental' in tuning:
            self.global_fundamental.setValue(float(tuning['global_fundamental']))
        if 'add_sync' in tuning:
            self.add_sync_check.setChecked(bool(tuning['add_sync'] > 0.5 if isinstance(tuning['add_sync'], float) else tuning['add_sync']))
        self._apply_sync_octave(self.add_sync_octave, tuning, 'add')
        if 'add_sync_detune' in tuning:
            self.add_sync_detune.setValue(float(tuning['add_sync_detune']))
        if 'wave_sync' in tuning:
            self.wave_sync_check.setChecked(bool(tuning['wave_sync'] > 0.5 if isinstance(tuning['wave_sync'], float) else tuning['wave_sync']))
        self._apply_sync_octave(self.wave_sync_octave, tuning, 'wave')
        if 'wave_sync_detune' in tuning:
            self.wave_sync_detune.setValue(float(tuning['wave_sync_detune']))
        if 'fm_sync' in tuning:
            self.fm_sync_check.setChecked(bool(tuning['fm_sync'] > 0.5 if isinstance(tuning['fm_sync'], float) else tuning['fm_sync']))
        self._apply_sync_octave(self.fm_sync_octave, tuning, 'fm')
        if 'fm_sync_detune' in tuning:
            self.fm_sync_detune.setValue(float(tuning['fm_sync_detune']))
        if 'motion_sync' in tuning:
            self.motion_sync_check.setChecked(bool(tuning['motion_sync'] > 0.5 if isinstance(tuning['motion_sync'], float) else tuning['motion_sync']))
        self._apply_sync_octave(self.motion_sync_octave, tuning, 'motion')
        if 'motion_sync_detune' in tuning:
            self.motion_sync_detune.setValue(float(tuning['motion_sync_detune']))

    def _apply_sync_octave(self, slider, tuning, prefix):
        """Restore a sync octave slider, supporting the legacy combo-index format."""
        if f'{prefix}_sync_oct' in tuning:
            slider.setValue(int(round(tuning[f'{prefix}_sync_oct'])))
        elif f'{prefix}_sync_octave' in tuning:
            # Legacy: stored as a 0..6 combo index where index 3 == octave 0.
            slider.setValue(int(round(tuning[f'{prefix}_sync_octave'])) - 3)

    # === Preset callbacks ===

    def _on_preset_clicked(self, index):
        """Handle preset button click."""
        if self._preset_save_mode:
            # Save current state to preset
            self.preset_manager.save_preset(index, self.mixer, self.audio_engine.effects, self._capture_tuning_state())
            # Auto-disable save mode after saving
            self._preset_save_mode = False
            self.preset_save_mode_btn.setChecked(False)
            self._update_preset_buttons()
        else:
            # Recall preset
            if self.preset_manager.has_preset(index):
                self.preset_manager.recall_preset(index, self.mixer, self.audio_engine.effects, self._capture_tuning_state())
                self._update_preset_buttons()
                # Update UI only for instant recall (not interpolating)
                # For interpolating presets, the timer loop handles UI sync
                if not self.preset_manager.is_interpolating():
                    self._sync_ui_from_mixer()

    def _on_preset_save_mode_toggled(self, checked):
        """Toggle between save and recall mode."""
        self._preset_save_mode = checked
        self._update_preset_buttons()

    def _on_clear_all_presets(self):
        """Clear all presets with confirmation dialog."""
        from PyQt6.QtWidgets import QMessageBox

        # Count how many presets are saved
        preset_count = sum(1 for i in range(8) if self.preset_manager.has_preset(i))
        if preset_count == 0:
            QMessageBox.information(self, "No Presets",
                                    "There are no saved presets to clear.")
            return

        # Confirmation dialog
        reply = QMessageBox.question(
            self, "Clear All Presets",
            f"Delete all {preset_count} saved preset{'s' if preset_count != 1 else ''}?\n\n"
            "This cannot be undone.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )

        if reply == QMessageBox.StandardButton.Yes:
            self.preset_manager.clear_all_presets()
            self._update_preset_buttons()

    def _update_preset_buttons(self):
        """Update preset button styles based on state."""
        for i, btn in enumerate(self.preset_buttons):
            has_preset = self.preset_manager.has_preset(i)
            if self._preset_save_mode:
                # Save mode - all buttons ready to save, filled ones show different color
                if has_preset:
                    btn.setStyleSheet("""
                        QPushButton {
                            background-color: #a54a4a;
                            border: 1px solid #c55a5a;
                            border-radius: 4px;
                            padding: 4px;
                        }
                        QPushButton:hover {
                            background-color: #c55a5a;
                            border-color: #e06a6a;
                        }
                        QPushButton:pressed {
                            background-color: #853a3a;
                            border-color: #a54a4a;
                        }
                    """)
                else:
                    btn.setStyleSheet("""
                        QPushButton {
                            background-color: #5a4a4a;
                            border: 1px solid #7a5a5a;
                            border-radius: 4px;
                            padding: 4px;
                        }
                        QPushButton:hover {
                            background-color: #7a5a5a;
                            border-color: #9a6a6a;
                        }
                        QPushButton:pressed {
                            background-color: #4a3a3a;
                            border-color: #6a4a4a;
                        }
                    """)
            else:
                # Recall mode - filled presets are highlighted, empty are dimmed
                if has_preset:
                    btn.setStyleSheet("""
                        QPushButton {
                            background-color: #4a6a8a;
                            border: 1px solid #5a7a9a;
                            border-radius: 4px;
                            padding: 4px;
                        }
                        QPushButton:hover {
                            background-color: #5a7a9a;
                            border-color: #6a8aaa;
                        }
                        QPushButton:pressed {
                            background-color: #3a5a7a;
                            border-color: #4a6a8a;
                        }
                    """)
                else:
                    btn.setStyleSheet("""
                        QPushButton {
                            color: #666;
                            background-color: #3a3a3a;
                            border: 1px solid #4a4a4a;
                            border-radius: 4px;
                            padding: 4px;
                        }
                        QPushButton:hover {
                            background-color: #4a4a4a;
                            border-color: #5a5a5a;
                            color: #888;
                        }
                        QPushButton:pressed {
                            background-color: #2a2a2a;
                            border-color: #3a3a3a;
                        }
                    """)

    def _update_preset_interpolation(self):
        """Update preset interpolation (called from main timer)."""
        import time
        now = time.time()
        if self._last_update_time is not None:
            delta = now - self._last_update_time
            was_interpolating = self.preset_manager.is_interpolating()
            if was_interpolating:
                self.preset_manager.update_interpolation(self.mixer, delta)
                # Update UI to reflect interpolated values (but skip MIDI flood)
                self._sync_ui_from_mixer(skip_midi_feedback=True)
                # Send feedback only when interpolation completes
                if not self.preset_manager.is_interpolating():
                    self.midi_mapping.send_all_feedback()
        self._last_update_time = now

    def _sync_ui_from_mixer(self, skip_midi_feedback=False):
        """Sync UI controls with current mixer/synth state."""
        # Block signals during update to prevent feedback loops
        self._block_synth_signals(True)

        try:
            # Update mixer widget levels
            for name, level in self.mixer.levels.items():
                self.mixer_widget.set_channel_level(name, level)

            # Update additive synth sliders (use target values for smoothed params)
            add_synth = self.mixer.get_synth('additive')
            self.add_freq_min.setValue(add_synth._target_min_freq)
            self.add_freq_max.setValue(add_synth._target_max_freq)
            self.add_brightness.setValue(add_synth._target_brightness)
            self.add_tilt.setValue(add_synth._target_tilt)
            self.add_smoothing.setValue(add_synth.smoothing)
            self.add_spread.setValue(add_synth._target_spread)
            self.add_waveform.setCurrentText(add_synth.waveform)
            self.add_harmonic.setChecked(bool(add_synth.harmonic_mode))
            self.add_fundamental.setValue(add_synth.fundamental)
            self.add_sub_level.setValue(add_synth._target_sub_level)
            self.add_sub_octave.setCurrentText(str(add_synth.sub_octave))
            # Intuitive mapping checkboxes
            self.add_pitch_spacing.setChecked(add_synth.pitch_follows_spacing)
            self.add_contrast_brightness.setChecked(add_synth.contrast_to_brightness)
            self.add_spacing_timbre.setChecked(add_synth.spacing_to_brightness)
            # Pitch range sliders
            self.add_pitch_min.setValue(add_synth._pitch_min)
            self.add_pitch_max.setValue(add_synth._pitch_max)
            # Update UI state based on checkboxes
            self._on_pitch_spacing_changed(add_synth.pitch_follows_spacing)
            self._update_add_brightness_enabled()

            # Update waveform synth sliders (use target values for smoothed params)
            wave_synth = self.mixer.get_synth('waveform')
            self.wave_octave.setValue(int(wave_synth.octave))
            self.wave_brightness.setValue(wave_synth._target_brightness)
            self.wave_smoothing.setValue(wave_synth.smoothing)
            self.wave_cycles.setValue(wave_synth._target_harmonics)
            self.wave_morph_rate.setValue(wave_synth.morph_rate)
            self.wave_sub_level.setValue(wave_synth._target_sub_level)
            self.wave_spread.setValue(wave_synth._target_spread)
            self.wave_fold.setValue(wave_synth._target_fold_amount)

            # Update FM synth sliders (use target values for smoothed params)
            fm_synth = self.mixer.get_synth('fm')
            self.fm_ratio.setValue(fm_synth._target_mod_ratio)
            self.fm_depth.setValue(fm_synth._target_max_mod_index)
            self.fm_feedback.setValue(fm_synth._target_feedback)
            self.fm_mod_waveform.setCurrentText(fm_synth.mod_waveform)
            self.fm_carrier_waveform.setCurrentText(fm_synth.carrier_waveform)
            self.fm_op2_enabled.setChecked(fm_synth.op2_enabled)
            self.fm_op2_ratio.setValue(fm_synth._target_op2_ratio)
            self.fm_op2_amount.setValue(fm_synth._target_op2_amount)
            self.fm_carrier.setValue(fm_synth.target_carrier_freq)
            # Reverse-map chaos_smoothing (0.01-0.5) back to slider range (0-1)
            self.fm_chaos.setValue((fm_synth.chaos_smoothing - 0.01) / 0.49)
            # Intuitive mapping checkbox
            self.fm_pitch_spacing.setChecked(fm_synth.pitch_follows_spacing)
            self._on_fm_pitch_spacing_changed(fm_synth.pitch_follows_spacing)
            # Fringe-driven FM controls
            self.fm_contrast_mod.setChecked(fm_synth.contrast_to_mod)
            self.fm_contrast_sens.setValue(fm_synth.contrast_sensitivity)
            self.fm_chaos_boost.setValue(fm_synth.chaos_boost)
            self.fm_spacing_ratio.setChecked(fm_synth.spacing_to_ratio)
            self.fm_peaks_depth.setChecked(fm_synth.peaks_to_depth)
            self.fm_peaks_op2.setChecked(fm_synth.peaks_to_op2)
            self.fm_spacing_harmonic.setChecked(fm_synth.spacing_to_harmonic_ratio)
            self._update_fm_override_enables()

            # Update motion synth sliders (use target values for smoothed params)
            motion_synth = self.mixer.get_synth('motion')
            self.motion_intensity.setValue(motion_synth._target_intensity)
            self.motion_threshold.setValue(motion_synth.motion_threshold)
            self.motion_pitch.setValue(motion_synth._target_pulse_freq_audio)
            self.motion_attack.setValue(motion_synth.attack)
            self.motion_waveform.setCurrentText(motion_synth.waveform)
            self.motion_noise.setCurrentText(motion_synth.noise_type)
            self.motion_mod_amount.setValue(self.mixer.motion_mod_amount)
            self.motion_decay.setValue(motion_synth.pulse_decay)
            self.motion_brightness.setValue(motion_synth._target_brightness)

            # Update effects UI
            effects = self.audio_engine.effects
            self.fx_chorus_enable.setChecked(effects.chorus.enabled)
            self.fx_chorus_mix.setValue(effects.chorus._target_mix)
            self.fx_chorus_rate.setValue(effects.chorus._target_rate)
            self.fx_chorus_depth.setValue(effects.chorus._target_depth)
            self.fx_delay_enable.setChecked(effects.delay.enabled)
            self.fx_delay_mix.setValue(effects.delay._target_mix)
            self.fx_delay_time.setValue(effects.delay._target_time)
            self.fx_delay_feedback.setValue(effects.delay._target_feedback)
            self.fx_delay_damp.setValue(effects.delay.damping)
            self.fx_reverb_enable.setChecked(effects.reverb.enabled)
            self.fx_reverb_mix.setValue(effects.reverb._target_mix)
            self.fx_reverb_decay.setValue(effects.reverb._target_decay)
            self.fx_reverb_damp.setValue(effects.reverb.damping)

            # Update global tuning controls from last applied preset state
            last_state = self.preset_manager._last_applied_state
            if last_state and 'tuning' in last_state:
                self._apply_tuning_state(last_state['tuning'])
        finally:
            self._block_synth_signals(False)

        # Apply global tuning to synths (sync checkboxes were just restored, need to apply them)
        self._apply_tuning_sync()

        # Send MIDI feedback to update controller LEDs/rings
        if not skip_midi_feedback:
            self.midi_mapping.send_all_feedback()

    def _block_synth_signals(self, block):
        """Block or unblock signals from synth parameter widgets."""
        widgets = [
            # Additive
            self.add_freq_min, self.add_freq_max, self.add_brightness,
            self.add_tilt, self.add_smoothing, self.add_spread,
            self.add_waveform, self.add_harmonic, self.add_fundamental,
            self.add_sub_level, self.add_sub_octave,
            self.add_pitch_spacing, self.add_contrast_brightness,
            self.add_spacing_timbre,
            self.add_pitch_min, self.add_pitch_max,
            # Waveform
            self.wave_octave, self.wave_brightness, self.wave_smoothing,
            self.wave_cycles, self.wave_morph_rate,
            self.wave_sub_level, self.wave_spread, self.wave_fold,
            # FM
            self.fm_carrier, self.fm_ratio, self.fm_depth, self.fm_feedback,
            self.fm_chaos,
            self.fm_mod_waveform, self.fm_carrier_waveform, self.fm_op2_enabled,
            self.fm_op2_ratio, self.fm_op2_amount, self.fm_pitch_spacing,
            self.fm_contrast_mod, self.fm_contrast_sens, self.fm_chaos_boost,
            self.fm_spacing_ratio, self.fm_peaks_depth, self.fm_peaks_op2,
            self.fm_spacing_harmonic,
            # Motion
            self.motion_intensity, self.motion_threshold, self.motion_pitch,
            self.motion_attack, self.motion_decay, self.motion_brightness,
            self.motion_waveform, self.motion_noise,
            self.motion_mod_amount,
            # Effects
            self.fx_chorus_enable, self.fx_chorus_mix, self.fx_chorus_rate,
            self.fx_chorus_depth,
            self.fx_delay_enable, self.fx_delay_mix, self.fx_delay_time,
            self.fx_delay_feedback, self.fx_delay_damp,
            self.fx_reverb_enable, self.fx_reverb_mix, self.fx_reverb_decay,
            self.fx_reverb_damp,
            # Global tuning
            self.global_fundamental,
            self.add_sync_check, self.add_sync_octave, self.add_sync_detune,
            self.wave_sync_check, self.wave_sync_octave, self.wave_sync_detune,
            self.fm_sync_check, self.fm_sync_octave, self.fm_sync_detune,
            self.motion_sync_check, self.motion_sync_octave, self.motion_sync_detune,
        ]
        for widget in widgets:
            widget.blockSignals(block)

    # === Camera/Input callbacks ===

    def _scan_devices(self):
        """Scan for available capture devices."""
        self.device_combo.clear()
        devices = CameraCapture.list_devices()
        if devices:
            for device_id, desc in devices:
                self.device_combo.addItem(desc, device_id)
        else:
            self.device_combo.addItem("No devices found", -1)

    def _toggle_camera(self, checked):
        """Toggle camera capture."""
        if checked:
            device_id = self.device_combo.currentData()
            if device_id is not None and device_id >= 0:
                if self.camera.start(device_id):
                    self.camera_btn.setText("Stop Camera")
                    self.camera_status.setText("Starting...")
                    self.camera_status.setStyleSheet("color: #7a7;")
                else:
                    self.camera_btn.setChecked(False)
                    self.camera_status.setText(f"Error: {self.camera.last_error}")
                    self.camera_status.setStyleSheet("color: #a77;")
            else:
                self.camera_btn.setChecked(False)
                self.camera_status.setText("No device selected")
        else:
            self.camera.stop()
            self.camera_btn.setText("Start Camera")
            self.camera_status.setText("Stopped")
            self.camera_status.setStyleSheet("color: #888;")

    def _on_blend_changed(self, value):
        """Handle source blend slider change."""
        self.source_blend = value

    def _on_resolution_changed(self, index):
        """Handle resolution dropdown change."""
        resolution = self.resolution_combo.currentData()
        if resolution:
            width, height = resolution
            self.generator.set_resolution(width, height)

    def _on_flip_changed(self):
        """Handle flip checkbox changes."""
        self.camera.set_flip(self.flip_h_check.isChecked(),
                            self.flip_v_check.isChecked())

    def _on_roi_changed(self):
        """Handle ROI slider changes."""
        self.camera.set_roi(self.roi_x.value(),
                           self.roi_y.value(),
                           self.roi_zoom.value())

    def _update_meters(self):
        """Update mixer meters and audio stats."""
        if not self.audio_engine.running:
            self.audio_stats_label.setText("Audio: stopped")
            self.audio_stats_label.setStyleSheet("color: #888; font-family: monospace; font-size: 11px;")
            return

        # Update mixer meters
        channel_levels = {
            name: self.mixer.get_channel_peak(name)
            for name in self.mixer.synths.keys()
        }
        master_level = self.mixer.get_master_peak()
        self.mixer_widget.update_meters(channel_levels, master_level)

        # Update audio visualizer with synth levels
        self.audio_visualizer.update_synth_levels(channel_levels)

        # Update oscilloscope with recent audio samples
        if hasattr(self.audio_engine, 'get_recent_samples'):
            samples = self.audio_engine.get_recent_samples()
            if samples is not None:
                self.audio_visualizer.update_waveform(samples)

        # Update audio stats
        stats = self.audio_engine.get_audio_stats()
        cpu_pct = stats['cpu_load'] * 100
        cb_ms = stats['callback_time_ms']
        buf_ms = stats['buffer_time_ms']
        underruns = stats['underrun_count']

        # Color based on CPU load
        if cpu_pct > 80:
            color = "#f44"  # Red - critical
        elif cpu_pct > 50:
            color = "#fa4"  # Orange - warning
        else:
            color = "#4a4"  # Green - good

        stats_text = f"CPU: {cpu_pct:.0f}% ({cb_ms:.1f}/{buf_ms:.1f}ms)"
        if underruns > 0:
            stats_text += f" | Underruns: {underruns}"
            color = "#f44"

        self.audio_stats_label.setText(stats_text)
        self.audio_stats_label.setStyleSheet(f"color: {color}; font-family: monospace; font-size: 11px;")

        # Update status bar
        self._update_status_bar()

    # === Pattern callbacks ===

    def _on_pattern_type_changed(self, index):
        """Handle pattern type change."""
        types = ['circular', 'linear', 'newton_rings']
        self.generator.pattern_type = types[index]

    def _on_line_position_changed(self, value):
        """Handle line position change. Inverted so fader up = line up."""
        self._line_pos_target = 1.0 - value

    def _toggle_animation(self, checked):
        """Toggle phase animation."""
        self.animating = checked
        self.animate_btn.setText("Stop" if checked else "Animate")

    def _update_pattern(self):
        """Update the pattern display and feed audio engine."""
        import time

        # Track video FPS
        self._frame_count += 1
        current_time = time.time()
        if self._last_fps_time is not None and current_time - self._last_fps_time >= 1.0:
            self._current_fps = self._frame_count / (current_time - self._last_fps_time)
            self._frame_count = 0
            self._last_fps_time = current_time
        elif self._last_fps_time is None:
            self._last_fps_time = current_time
            self._current_fps = 0

        # Update preset interpolation
        self._update_preset_interpolation()

        # Animate phase if enabled
        if self.animating:
            self.generator.phase += self.animation_speed
            if self.generator.phase > 2 * np.pi:
                self.generator.phase -= 2 * np.pi
            # Update slider without triggering callback
            self.phase_slider.slider.blockSignals(True)
            self.phase_slider.setValue(self.generator.phase)
            self.phase_slider.slider.blockSignals(False)

        # Get camera pattern if available
        cam_pattern = None
        if self.camera.is_running():
            cam_pattern = self.camera.get_frame()
            # Update camera status with detailed info
            status = self.camera.get_status()
            self.camera_status.setText(status)
            if cam_pattern is None:
                self.camera_status.setStyleSheet("color: #a77;")  # Red-ish for problems
            else:
                self.camera_status.setStyleSheet("color: #7a7;")  # Green for working

        # Skip simulator when fully crossfaded to camera (performance optimization)
        sim_pattern = None
        if self.source_blend >= 1.0 and cam_pattern is not None:
            pattern = cam_pattern
        else:
            # Generate simulator pattern
            sim_pattern = self.generator.generate()

            # Blend sources based on blend slider
            if cam_pattern is not None and self.source_blend > 0:
                # Resize camera to match simulator resolution if needed
                if cam_pattern.shape != sim_pattern.shape:
                    cam_pattern = cv2.resize(cam_pattern,
                                            (sim_pattern.shape[1], sim_pattern.shape[0]),
                                            interpolation=cv2.INTER_LINEAR)

                # Blend: output = sim * (1-blend) + cam * blend
                blend = self.source_blend
                pattern = (sim_pattern.astype(float) * (1 - blend) +
                          cam_pattern.astype(float) * blend).astype(np.uint8)
            else:
                pattern = sim_pattern

        # Update pattern display
        self.pattern_display.update_pattern(pattern)

        # Smooth line position toward target (~60fps, smooth factor gives ~100ms glide)
        self._line_pos_current += (self._line_pos_target - self._line_pos_current) * 0.15
        line_pos = self._line_pos_current
        self.pattern_display.set_line_position(line_pos)
        line = self.generator.get_line(pattern, line_pos)
        self.line_display.update_line(line)

        # Build a pre-tonal contrast line so measured contrast reflects TRUE optical
        # fringe visibility (the camera's auto-contrast/CLAHE otherwise pins it ~100%).
        contrast_line = None
        if cam_pattern is not None and self.source_blend > 0:
            cam_raw = self.camera.get_frame_pretonal()
            if cam_raw is not None:
                if cam_raw.shape != pattern.shape:
                    cam_raw = cv2.resize(cam_raw, (pattern.shape[1], pattern.shape[0]),
                                         interpolation=cv2.INTER_LINEAR)
                cam_raw_line = self.generator.get_line(cam_raw, line_pos)
                if self.source_blend >= 1.0 or sim_pattern is None:
                    contrast_line = cam_raw_line
                else:
                    sim_line = self.generator.get_line(sim_pattern, line_pos)
                    b = self.source_blend
                    contrast_line = (sim_line.astype(float) * (1 - b) +
                                     cam_raw_line.astype(float) * b)

        # Perform FFT analysis (contrast from the pre-tonal line when available)
        fft_result = self.analyzer.analyze(line, contrast_line=contrast_line)

        # Update FFT display
        self.fft_display.update_spectrum(fft_result['magnitudes'])

        # Update info labels
        self.dominant_freq_label.setText(
            f"Dominant: bin {fft_result['dominant_freq']} "
            f"({fft_result['dominant_freq_norm']:.3f})"
        )
        self.centroid_label.setText(
            f"Centroid: {fft_result['spectral_centroid']:.4f}"
        )
        self.spacing_label.setText(
            f"Spacing: {fft_result['fringe_spacing']:.1f} px"
        )
        self.contrast_label.setText(
            f"Contrast: {fft_result['contrast']:.2f}"
        )

        # Update pattern display with fringe peaks and contrast (for overlay)
        self.pattern_display.set_fringe_peaks(fft_result.get('fringe_peaks'))
        self.pattern_display.set_contrast(fft_result.get('contrast', 0.5))

        # Update analysis terminal
        num_peaks = len(fft_result.get('fringe_peaks', []))
        self.analysis_terminal.update_metrics(
            spacing=fft_result['fringe_spacing'],
            contrast=fft_result['contrast'],
            centroid=fft_result['spectral_centroid'],
            num_peaks=num_peaks,
            visibility=fft_result.get('fringe_visibility', 0.0)
        )

        # Calculate motion
        motion = 0.0
        if self._prev_line is not None and len(line) == len(self._prev_line):
            diff = np.abs(line.astype(float) - self._prev_line.astype(float))
            motion = np.mean(diff) / 255.0
        self._prev_line = line.copy()

        # Feed data to audio engine
        if self.audio_engine.running:
            self.audio_engine.set_fft_data(fft_result)
            self.audio_engine.set_line_data(line)
            self.audio_engine.set_motion_data(motion)

    # === Presets ===

    def _preset_aligned(self):
        """Set perfectly aligned pattern."""
        self.center_x_slider.setValue(0.5)
        self.center_y_slider.setValue(0.5)
        self.tilt_x_slider.setValue(0)
        self.tilt_y_slider.setValue(0)
        self.defocus_slider.setValue(0)
        self.contrast_slider.setValue(0.9)
        self.noise_slider.setValue(0)
        self.spacing_slider.setValue(40)

    def _preset_misaligned(self):
        """Set misaligned pattern."""
        self.center_x_slider.setValue(0.35)
        self.center_y_slider.setValue(0.55)
        self.tilt_x_slider.setValue(0.3)
        self.tilt_y_slider.setValue(-0.2)
        self.defocus_slider.setValue(0.4)
        self.contrast_slider.setValue(0.6)

    def _preset_tilted(self):
        """Set tilted/linear-ish pattern."""
        self.pattern_type_combo.setCurrentIndex(0)
        self.tilt_x_slider.setValue(0.8)
        self.tilt_y_slider.setValue(0.3)
        self.center_x_slider.setValue(0.5)
        self.center_y_slider.setValue(0.5)
        self.defocus_slider.setValue(0)
        self.spacing_slider.setValue(25)

    def _preset_noisy(self):
        """Set noisy, low contrast pattern."""
        self.contrast_slider.setValue(0.3)
        self.noise_slider.setValue(0.4)
        self.beam_width_slider.setValue(1.2)

    def _apply_direct_mode(self):
        """Configure a 'stable drone' honest-sonification routing for performance.

        Pitch stays put (no seasick wander); the fringes drive TIMBRE instead:
        spacing -> brightness/harmonic richness, contrast -> loudness. The fringe
        gate keeps the sound contingent on a real interference pattern existing.
        """
        add_synth = self.mixer.get_synth('additive')
        fm_synth = self.mixer.get_synth('fm')

        # Stable pitch: make sure nothing is driving pitch from the (noisy) spacing.
        add_synth.set_pitch_follows_spacing(False)
        fm_synth.set_pitch_follows_spacing(False)

        # Spacing -> timbre (pitch-stable): narrow fringes = bright, wide = dark.
        # Spacing owns brightness, so leave contrast free for loudness in the engine.
        add_synth.set_spacing_to_brightness(True)
        add_synth.set_contrast_to_brightness(False)
        # NB: FM spacing->mod-ratio intentionally left untouched here. It moves the
        # harmonic spectrum and can read as a pitch warble, so Direct Mode no longer
        # forces it on (leave it to taste in the FM panel).

        # Foreground the direct engines; pull FM/motion back (raise their faders
        # again for extra colour). Levels sync to the mixer faders below.
        self.mixer.set_level('additive', 0.7)
        self.mixer.set_level('waveform', 0.5)
        self.mixer.set_level('fm', 0.0)
        self.mixer.set_level('motion', 0.0)

        # Arm the fringe-presence gate and proportional loudness.
        self.audio_engine.set_fringe_gate_enabled(True)
        self.audio_engine.set_confidence_to_level(True)

        # Reflect all of this in the UI (faders + intuitive-mapping checkboxes).
        self._sync_ui_from_mixer()

    # ─────────────────────────────────────────────────────────────────
    # Global Tuning Methods
    # ─────────────────────────────────────────────────────────────────

    def _on_add_freq_changed(self, value):
        """Handle additive frequency slider change."""
        # Only apply if not synced to global fundamental
        if not self.add_sync_check.isChecked():
            self.mixer.get_synth('additive').set_frequency_range(
                self.add_freq_min.value(), self.add_freq_max.value())

    def _on_fm_carrier_changed(self, value):
        """Handle FM carrier frequency slider change."""
        # Only apply if not synced to global fundamental
        if not self.fm_sync_check.isChecked():
            self.mixer.get_synth('fm').set_carrier_freq(value)

    def _on_motion_pitch_changed(self, value):
        """Handle motion pitch slider change."""
        # Only apply if not synced to global fundamental
        if not self.motion_sync_check.isChecked():
            self.mixer.get_synth('motion').set_pitch(value)

    def _on_add_fundamental_changed(self, value):
        """Handle additive fundamental slider change."""
        # Only apply if not synced to global fundamental
        if not self.add_sync_check.isChecked():
            self.mixer.get_synth('additive').set_fundamental(value)

    def _on_add_harmonic_changed(self, checked):
        """Handle harmonic mode checkbox change."""
        # Only apply if not synced (sync controls harmonic mode)
        if not self.add_sync_check.isChecked():
            self.mixer.get_synth('additive').set_harmonic_mode(checked, self.add_fundamental.value())
        # Harmonic mode bypasses min/max freq range - grey them out
        # But only if pitch-follows-spacing isn't already controlling them
        # And only if not synced (sync also controls this)
        if not self.add_pitch_spacing.isChecked() and not self.add_sync_check.isChecked():
            self.add_freq_min.setEnabled(not checked)
            self.add_freq_max.setEnabled(not checked)
            # Fundamental is used in harmonic mode, enable it
            self.add_fundamental.setEnabled(True)

    def _on_pitch_spacing_changed(self, checked):
        """Handle additive pitch-follows-spacing toggle."""
        # When pitch follows spacing, disable global tuning sync (they conflict)
        if checked:
            if self.add_sync_check.isChecked():
                self.add_sync_check.blockSignals(True)
                self.add_sync_check.setChecked(False)
                self.add_sync_check.blockSignals(False)
                self.mixer.get_synth('additive').unsync()
            # Disable the sync checkbox and labels while pitch-follows-spacing is active
            self.add_sync_check.setEnabled(False)
            self.add_sync_oct_label.setStyleSheet("color: #555;")
            self.add_sync_detune_label.setStyleSheet("color: #555;")
            # Also disable global tuning octave/detune controls
            self.add_sync_octave.setEnabled(False)
            self.add_sync_detune.setEnabled(False)
            # Spacing->pitch forces harmonic mode on - show it checked and greyed
            self.add_harmonic.blockSignals(True)
            self.add_harmonic.setChecked(True)
            self.add_harmonic.blockSignals(False)
            self.add_harmonic.setEnabled(False)
            # Also disable min/max freq sliders and fundamental (pitch is controlled by spacing)
            self.add_freq_min.setEnabled(False)
            self.add_freq_max.setEnabled(False)
            self.add_fundamental.setEnabled(False)
            # Enable pitch range controls for spacing mode
            self.add_pitch_range_label.setStyleSheet("color: #aaa; font-size: 11px;")
            self.add_pitch_min.setEnabled(True)
            self.add_pitch_max.setEnabled(True)
        else:
            # Re-enable controls
            self.add_sync_check.setEnabled(True)
            self.add_sync_oct_label.setStyleSheet("")
            self.add_sync_detune_label.setStyleSheet("")
            self.add_sync_octave.setEnabled(True)
            self.add_sync_detune.setEnabled(True)
            # Re-enable harmonic mode checkbox (keep current state - don't force unchecked)
            self.add_harmonic.setEnabled(True)
            # Re-enable freq controls based on current harmonic mode state
            harmonic_on = self.add_harmonic.isChecked()
            self.add_freq_min.setEnabled(not harmonic_on)
            self.add_freq_max.setEnabled(not harmonic_on)
            # Enable fundamental (used by harmonic mode)
            self.add_fundamental.setEnabled(True)
            # Disable pitch range controls (not in spacing mode)
            self.add_pitch_range_label.setStyleSheet("color: #555; font-size: 11px;")
            self.add_pitch_min.setEnabled(False)
            self.add_pitch_max.setEnabled(False)

    def _on_contrast_brightness_changed(self, checked):
        """Handle additive contrast-to-brightness toggle."""
        self._update_add_brightness_enabled()

    def _on_spacing_timbre_changed(self, checked):
        """Handle additive spacing-to-brightness (timbre) toggle."""
        self._update_add_brightness_enabled()

    def _update_add_brightness_enabled(self):
        """Manual brightness is disabled while anything is driving it automatically."""
        auto = (self.add_contrast_brightness.isChecked()
                or self.add_spacing_timbre.isChecked())
        self.add_brightness.setEnabled(not auto)

    def _update_fm_override_enables(self, *_):
        """Grey out FM sliders that are currently being driven by a fringe mapping."""
        # Spacing -> Harmonic Ratio drives the Mod Ratio slider.
        self.fm_ratio.setEnabled(not self.fm_spacing_harmonic.isChecked())
        # Peaks -> Op2 Amount drives the Op2 Amount slider.
        self.fm_op2_amount.setEnabled(not self.fm_peaks_op2.isChecked())

    def _on_fm_pitch_spacing_changed(self, checked):
        """Handle FM pitch-follows-spacing toggle."""
        if checked:
            # Disable global tuning sync for FM
            if self.fm_sync_check.isChecked():
                self.fm_sync_check.blockSignals(True)
                self.fm_sync_check.setChecked(False)
                self.fm_sync_check.blockSignals(False)
                self.mixer.get_synth('fm').unsync()
            self.fm_sync_check.setEnabled(False)
            self.fm_sync_oct_label.setStyleSheet("color: #555;")
            self.fm_sync_detune_label.setStyleSheet("color: #555;")
            # Also disable global tuning octave/detune controls
            self.fm_sync_octave.setEnabled(False)
            self.fm_sync_detune.setEnabled(False)
            # Disable carrier freq slider
            self.fm_carrier.setEnabled(False)
        else:
            self.fm_sync_check.setEnabled(True)
            self.fm_sync_oct_label.setStyleSheet("")
            self.fm_sync_detune_label.setStyleSheet("")
            self.fm_sync_octave.setEnabled(True)
            self.fm_sync_detune.setEnabled(True)
            self.fm_carrier.setEnabled(True)

    def _on_fundamental_changed(self, freq):
        """Handle global fundamental frequency change."""
        # Update any synced synths
        self._apply_tuning_sync()

    def _on_tuning_sync_changed(self):
        """Handle sync checkbox or octave change."""
        self._apply_tuning_sync()

    def _apply_tuning_sync(self):
        """Apply current tuning sync settings to all synths."""
        fundamental = self.global_fundamental.value()

        # Helper to apply detune in cents
        def detune_freq(freq, cents):
            return freq * (2 ** (cents / 1200.0))

        # Additive synth
        add_synth = self.mixer.get_synth('additive')
        if self.add_sync_check.isChecked():
            octave = int(round(self.add_sync_octave.value()))
            cents = self.add_sync_detune.value()
            detuned_fundamental = detune_freq(fundamental, cents)
            add_synth.sync_to_fundamental(detuned_fundamental, octave)
            # Update UI to reflect harmonic mode is now on and grey out conflicting controls
            self.add_harmonic.blockSignals(True)
            self.add_harmonic.setChecked(True)
            self.add_harmonic.blockSignals(False)
            self.add_harmonic.setEnabled(False)
            self.add_freq_min.setEnabled(False)
            self.add_freq_max.setEnabled(False)
            self.add_fundamental.setEnabled(False)
        else:
            # Don't call unsync() here - it would disable harmonic mode
            # Just re-enable controls (unless pitch-follows-spacing is on)
            if not self.add_pitch_spacing.isChecked():
                self.add_harmonic.setEnabled(True)
                self.add_freq_min.setEnabled(not self.add_harmonic.isChecked())
                self.add_freq_max.setEnabled(not self.add_harmonic.isChecked())
                self.add_fundamental.setEnabled(True)

        # Waveform synth
        wave_synth = self.mixer.get_synth('waveform')
        if self.wave_sync_check.isChecked():
            octave = int(round(self.wave_sync_octave.value()))
            cents = self.wave_sync_detune.value()
            detuned_fundamental = detune_freq(fundamental, cents)
            wave_synth.sync_to_fundamental(detuned_fundamental, octave)
        # No else needed - don't interfere with manual frequency settings

        # FM synth
        fm_synth = self.mixer.get_synth('fm')
        if self.fm_sync_check.isChecked():
            octave = int(round(self.fm_sync_octave.value()))
            cents = self.fm_sync_detune.value()
            detuned_fundamental = detune_freq(fundamental, cents)
            fm_synth.sync_to_fundamental(detuned_fundamental, octave)
            # Grey out carrier freq slider when synced
            self.fm_carrier.setEnabled(False)
        else:
            # Re-enable carrier freq slider (unless pitch-follows-spacing is on)
            if not self.fm_pitch_spacing.isChecked():
                self.fm_carrier.setEnabled(True)

        # Motion synth
        motion_synth = self.mixer.get_synth('motion')
        if self.motion_sync_check.isChecked():
            octave = int(round(self.motion_sync_octave.value()))
            cents = self.motion_sync_detune.value()
            detuned_fundamental = detune_freq(fundamental, cents)
            motion_synth.sync_to_fundamental(detuned_fundamental, octave)
            # Grey out pitch control when synced
            self.motion_pitch.setEnabled(False)
        else:
            self.motion_pitch.setEnabled(True)

    # ─────────────────────────────────────────────────────────────────
    # Application Icon
    # ─────────────────────────────────────────────────────────────────

    def _setup_icon(self):
        """Generate and set the application icon."""
        try:
            from .icon import ensure_icon
            icon_path = ensure_icon()
            if icon_path:
                self.setWindowIcon(QIcon(str(icon_path)))
        except Exception as e:
            print(f"Could not set app icon: {e}")

    # ─────────────────────────────────────────────────────────────────
    # Status Bar
    # ─────────────────────────────────────────────────────────────────

    def _setup_status_bar(self):
        """Setup status bar for performance monitoring."""
        status_bar = self.statusBar()
        status_bar.setStyleSheet("""
            QStatusBar {
                background-color: #1a1a1a;
                color: #aaa;
                font-family: monospace;
                font-size: 11px;
                padding: 0px;
                margin: 0px;
                max-height: 20px;
            }
            QStatusBar::item {
                border: none;
            }
        """)

        # Audio CPU indicator
        self.status_audio_cpu = QLabel("Audio: --")
        self.status_audio_cpu.setMinimumWidth(180)
        status_bar.addWidget(self.status_audio_cpu)

        # Separator
        sep1 = QLabel("|")
        sep1.setStyleSheet("color: #444;")
        status_bar.addWidget(sep1)

        # Video FPS indicator
        self.status_video_fps = QLabel("Video: --")
        self.status_video_fps.setMinimumWidth(100)
        status_bar.addWidget(self.status_video_fps)

        # Separator
        sep2 = QLabel("|")
        sep2.setStyleSheet("color: #444;")
        status_bar.addWidget(sep2)

        # Underrun indicator
        self.status_underruns = QLabel("Underruns: 0")
        self.status_underruns.setMinimumWidth(100)
        status_bar.addWidget(self.status_underruns)

        # Stretch to push source indicator to right
        status_bar.addPermanentWidget(QLabel(""))

        # Source indicator (permanent, right side)
        self.status_source = QLabel("Source: Simulator")
        status_bar.addPermanentWidget(self.status_source)

        # Frame counter for FPS calculation
        self._frame_count = 0
        self._last_fps_time = None
        self._current_fps = 0

    def _update_status_bar(self):
        """Update status bar with current performance stats."""
        # Audio stats
        if self.audio_engine.running:
            stats = self.audio_engine.get_audio_stats()
            cpu_pct = stats['cpu_load'] * 100
            cb_ms = stats['callback_time_ms']
            buf_ms = stats['buffer_time_ms']
            underruns = stats['underrun_count']

            # Color based on CPU load
            if cpu_pct > 80:
                color = "#f44"
            elif cpu_pct > 50:
                color = "#fa4"
            else:
                color = "#4a4"

            self.status_audio_cpu.setText(f"Audio CPU: {cpu_pct:.0f}% ({cb_ms:.1f}/{buf_ms:.1f}ms)")
            self.status_audio_cpu.setStyleSheet(f"color: {color};")

            # Underruns
            if underruns > 0:
                self.status_underruns.setText(f"Underruns: {underruns}")
                self.status_underruns.setStyleSheet("color: #f44;")
            else:
                self.status_underruns.setText("Underruns: 0")
                self.status_underruns.setStyleSheet("color: #4a4;")
        else:
            self.status_audio_cpu.setText("Audio: stopped")
            self.status_audio_cpu.setStyleSheet("color: #888;")

        # Video FPS (calculated in _update_pattern)
        fps = self._current_fps
        self.status_video_fps.setText(f"Video: {fps:.0f} fps")
        if fps < 20:
            self.status_video_fps.setStyleSheet("color: #f44;")
        elif fps < 30:
            self.status_video_fps.setStyleSheet("color: #fa4;")
        else:
            self.status_video_fps.setStyleSheet("color: #4a4;")

        # Source indicator
        if self.source_blend >= 1.0 and self.camera.is_running():
            self.status_source.setText("Source: Camera (sim off)")
            self.status_source.setStyleSheet("color: #4a4;")  # Green - optimized
        elif self.source_blend < 0.5:
            self.status_source.setText("Source: Simulator")
            self.status_source.setStyleSheet("")
        else:
            self.status_source.setText("Source: Camera")
            self.status_source.setStyleSheet("")

    # ─────────────────────────────────────────────────────────────────
    # MIDI Methods
    # ─────────────────────────────────────────────────────────────────

    def _setup_midi(self):
        """Setup MIDI widget registration and signal connections."""
        # Connect learn controller signals
        self.midi_learn.learnModeChanged.connect(self._on_midi_learn_mode_changed)
        self.midi_learn.waitingForCCChanged.connect(self._on_midi_waiting_changed)
        self.midi_learn.mappingCreated.connect(self._on_midi_mapping_created)
        self.midi_learn.mappingCleared.connect(self._on_midi_mapping_cleared)

        # Register all MIDI-mappable widgets
        self._register_midi_widgets()

        # Update mapping count display
        self._update_midi_mapping_count()

        # Scan for MIDI ports
        self._scan_midi_ports()

        # Try to auto-connect to last used port
        if self.midi_mapping.last_port:
            ports = MidiInputThread.list_ports()
            if self.midi_mapping.last_port in ports:
                idx = ports.index(self.midi_mapping.last_port)
                self.midi_port_combo.setCurrentIndex(idx)
                self.midi_connect_btn.setChecked(True)

    def _register_midi_widgets(self):
        """Register all widgets for MIDI mapping."""
        # Map of param_id -> widget
        widgets = {
            # Input/Camera controls
            'blend': self.blend_slider,
            'cam_brightness': self.cam_brightness,
            'cam_contrast': self.cam_contrast,
            'roi_x': self.roi_x,
            'roi_y': self.roi_y,
            'roi_zoom': self.roi_zoom,

            # Simulator controls
            'spacing': self.spacing_slider,
            'contrast': self.contrast_slider,
            'beam_width': self.beam_width_slider,
            'center_x': self.center_x_slider,
            'center_y': self.center_y_slider,
            'tilt_x': self.tilt_x_slider,
            'tilt_y': self.tilt_y_slider,
            'defocus': self.defocus_slider,
            'noise': self.noise_slider,
            'phase': self.phase_slider,
            'anim_speed': self.anim_speed_slider,

            # Analysis
            'line_pos': self.line_pos_slider,
            'peak_threshold': self.peak_threshold_slider,

            # Fringe gate envelope
            'gate_attack': self.gate_attack_slider,
            'gate_release': self.gate_release_slider,
            'gate_sensitivity': self.gate_sensitivity_slider,

            # Additive synth
            'add_freq_min': self.add_freq_min,
            'add_freq_max': self.add_freq_max,
            'add_brightness': self.add_brightness,
            'add_tilt': self.add_tilt,
            'add_smoothing': self.add_smoothing,
            'add_spread': self.add_spread,
            'add_fundamental': self.add_fundamental,
            'add_pitch_spacing': self.add_pitch_spacing,
            'add_contrast_brightness': self.add_contrast_brightness,
            'add_pitch_min': self.add_pitch_min,
            'add_pitch_max': self.add_pitch_max,
            'add_sub_level': self.add_sub_level,

            # Waveform synth
            'wave_octave': self.wave_octave,
            'wave_brightness': self.wave_brightness,
            'wave_smoothing': self.wave_smoothing,
            'wave_cycles': self.wave_cycles,
            'wave_morph_rate': self.wave_morph_rate,
            'wave_sub_level': self.wave_sub_level,
            'wave_spread': self.wave_spread,
            'wave_fold': self.wave_fold,

            # FM synth
            'fm_carrier': self.fm_carrier,
            'fm_ratio': self.fm_ratio,
            'fm_depth': self.fm_depth,
            'fm_feedback': self.fm_feedback,
            'fm_chaos': self.fm_chaos,
            'fm_op2_ratio': self.fm_op2_ratio,
            'fm_op2_amount': self.fm_op2_amount,
            'fm_pitch_spacing': self.fm_pitch_spacing,
            'fm_contrast_mod': self.fm_contrast_mod,
            'fm_contrast_sens': self.fm_contrast_sens,
            'fm_chaos_boost': self.fm_chaos_boost,
            'fm_spacing_ratio': self.fm_spacing_ratio,
            'fm_peaks_depth': self.fm_peaks_depth,
            'fm_peaks_op2': self.fm_peaks_op2,
            'fm_spacing_harmonic': self.fm_spacing_harmonic,

            # Motion synth
            'motion_intensity': self.motion_intensity,
            'motion_threshold': self.motion_threshold,
            'motion_pitch': self.motion_pitch,
            'motion_decay': self.motion_decay,
            'motion_attack': self.motion_attack,
            'motion_mod_amount': self.motion_mod_amount,
            'motion_brightness': self.motion_brightness,

            # Global tuning
            'global_fundamental': self.global_fundamental,
            'add_sync_octave': self.add_sync_octave,
            'wave_sync_octave': self.wave_sync_octave,
            'fm_sync_octave': self.fm_sync_octave,
            'motion_sync_octave': self.motion_sync_octave,
            'add_sync_detune': self.add_sync_detune,
            'wave_sync_detune': self.wave_sync_detune,
            'fm_sync_detune': self.fm_sync_detune,
            'motion_sync_detune': self.motion_sync_detune,

            # Sync checkboxes
            'add_sync_check': self.add_sync_check,
            'wave_sync_check': self.wave_sync_check,
            'fm_sync_check': self.fm_sync_check,
            'motion_sync_check': self.motion_sync_check,

            # Mode checkboxes
            'add_harmonic': self.add_harmonic,
            'fm_op2_enabled': self.fm_op2_enabled,

            # Global effects
            'fx_chorus_enable': self.fx_chorus_enable,
            'fx_chorus_mix': self.fx_chorus_mix,
            'fx_chorus_rate': self.fx_chorus_rate,
            'fx_chorus_depth': self.fx_chorus_depth,
            'fx_delay_enable': self.fx_delay_enable,
            'fx_delay_mix': self.fx_delay_mix,
            'fx_delay_time': self.fx_delay_time,
            'fx_delay_feedback': self.fx_delay_feedback,
            'fx_delay_damp': self.fx_delay_damp,
            'fx_reverb_enable': self.fx_reverb_enable,
            'fx_reverb_mix': self.fx_reverb_mix,
            'fx_reverb_decay': self.fx_reverb_decay,
            'fx_reverb_damp': self.fx_reverb_damp,

            # Performance macros
            'macro_complexity': self.macro_complexity,
            'macro_texture': self.macro_texture,
            'macro_harshness': self.macro_harshness,
        }

        # Add mixer widgets
        widgets.update(self.mixer_widget.get_midi_widgets())

        # Add preset buttons
        for i, btn in enumerate(self.preset_buttons):
            widgets[f'preset_{i + 1}'] = btn

        for param_id, widget in widgets.items():
            # Set param ID on widget
            if hasattr(widget, 'setMidiParamId'):
                widget.setMidiParamId(param_id)

            # Register with mapping manager
            self.midi_mapping.register_widget(param_id, widget)

            # Connect MIDI learn signals
            if hasattr(widget, 'midiMappingRequested'):
                widget.midiMappingRequested.connect(self.midi_learn.select_parameter)
            if hasattr(widget, 'midiMappingCleared'):
                widget.midiMappingCleared.connect(self.midi_learn.clear_mapping)

            # Connect feedback signal for MIDI output
            if hasattr(widget, 'feedbackNeeded'):
                widget.feedbackNeeded.connect(self.midi_mapping.send_feedback_from_widget)

    def _scan_midi_ports(self):
        """Scan for available MIDI input ports."""
        self.midi_port_combo.clear()

        if not MidiInputThread.is_available():
            self.midi_port_combo.addItem("mido not installed")
            self.midi_connect_btn.setEnabled(False)
            return

        ports = MidiInputThread.list_ports()
        if not ports:
            self.midi_port_combo.addItem("No MIDI devices")
            self.midi_connect_btn.setEnabled(False)
        else:
            for port in ports:
                self.midi_port_combo.addItem(port)
            self.midi_connect_btn.setEnabled(True)

    def _toggle_midi(self, checked):
        """Toggle MIDI connection."""
        if checked:
            port_name = self.midi_port_combo.currentText()
            if port_name and port_name not in ("No MIDI devices", "mido not installed"):
                success = self.midi_input.start(port_name)
                if success:
                    self.midi_status.setText(f"Connected: {port_name}")
                    self.midi_status.setProperty("connected", True)
                    self.midi_mapping.set_last_port(port_name)
                    # Open matching output port for feedback
                    self._open_midi_output(port_name)
                    # Send initial feedback to sync controller state
                    self.midi_mapping.send_all_feedback()
                else:
                    self.midi_status.setText(f"Error: {self.midi_input.last_error}")
                    self.midi_connect_btn.setChecked(False)
            else:
                self.midi_connect_btn.setChecked(False)
        else:
            self.midi_input.stop()
            self.midi_output.close()
            self.midi_status.setText("Disconnected")
            self.midi_status.setProperty("connected", False)

        # Refresh status label style
        self.midi_status.style().unpolish(self.midi_status)
        self.midi_status.style().polish(self.midi_status)

    @staticmethod
    def _midi_port_device_name(port_name: str) -> str:
        """Extract device identity from a MIDI port name by stripping direction suffixes.

        e.g. 'LCXL3 1 MIDI Out' -> 'lcxl3 1'
             'LCXL3 1 DAW In'  -> 'lcxl3 1'
             'Launch Control XL:Launch Control XL MIDI 1' -> 'launch control xl'
        """
        import re
        name = port_name.lower().strip()
        # Strip colon-separated backend suffix (e.g. "Device:Device MIDI 1")
        name = name.split(':')[0].strip()
        # Strip common directional suffixes
        name = re.sub(r'\s+(midi\s+)?(in|out|input|output|to din out\s*\d*)$', '', name).strip()
        # Strip trailing port number
        name = re.sub(r'\s+\d+$', '', name).strip()
        return name

    def _open_midi_output(self, input_port_name: str):
        """Try to open a matching MIDI output port for feedback."""
        output_ports = MidiOutputPort.list_ports()
        if not output_ports:
            print("MIDI output: no output ports available")
            return
        print(f"MIDI output: looking for match to input '{input_port_name}'")
        print(f"MIDI output: available output ports: {output_ports}")

        # Try exact match first
        for out_port in output_ports:
            if out_port == input_port_name:
                if self.midi_output.open(out_port):
                    return

        # Match by device name (strip directional suffixes like MIDI In/Out)
        input_device = self._midi_port_device_name(input_port_name)
        print(f"MIDI output: input device name = '{input_device}'")
        for out_port in output_ports:
            out_device = self._midi_port_device_name(out_port)
            print(f"MIDI output:   comparing '{out_device}' (from '{out_port}')")
            if input_device and out_device and input_device == out_device:
                if self.midi_output.open(out_port):
                    return

        print("MIDI output: no matching output port found")

    def _toggle_midi_learn(self, checked):
        """Toggle MIDI learn mode."""
        self.midi_learn.set_learn_mode(checked)

    def _on_midi_learn_mode_changed(self, active):
        """Handle MIDI learn mode toggle."""
        # Update all registered widgets
        for param_id, widget in self.midi_mapping._widgets.items():
            if hasattr(widget, 'setMidiLearnMode'):
                widget.setMidiLearnMode(active)

        # Update learn button state (in case triggered programmatically)
        self.midi_learn_btn.setChecked(active)

    def _on_midi_waiting_changed(self, param_id, waiting):
        """Handle widget waiting for CC."""
        widget = self.midi_mapping._widgets.get(param_id)
        if widget and hasattr(widget, 'setMidiAwaitingCC'):
            widget.setMidiAwaitingCC(waiting)

    def _on_midi_mapping_created(self, param_id, cc, channel):
        """Handle new mapping created."""
        widget = self.midi_mapping._widgets.get(param_id)
        if widget and hasattr(widget, 'setMidiMapped'):
            widget.setMidiMapped(True)
        self._update_midi_mapping_count()

    def _on_midi_mapping_cleared(self, param_id):
        """Handle mapping cleared."""
        widget = self.midi_mapping._widgets.get(param_id)
        if widget and hasattr(widget, 'setMidiMapped'):
            widget.setMidiMapped(False)
        self._update_midi_mapping_count()

    def _clear_all_midi_mappings(self):
        """Clear all MIDI mappings."""
        self.midi_mapping.clear_all_mappings()
        self._update_midi_mapping_count()

    def _update_midi_mapping_count(self):
        """Update the mapping count display."""
        count = self.midi_mapping.get_mapping_count()
        self.midi_mapping_count.setText(f"{count} mapping{'s' if count != 1 else ''}")

    def _process_midi(self):
        """Process pending MIDI messages (called from timer)."""
        # Detect disconnection and update UI
        if self.midi_connect_btn.isChecked() and not self.midi_input.is_connected():
            # Connection was lost - update UI to reflect this
            self.midi_connect_btn.setChecked(False)
            self.midi_status.setText(self.midi_input.status)
            self.midi_status.setProperty("connected", False)
            self.midi_status.style().unpolish(self.midi_status)
            self.midi_status.style().polish(self.midi_status)
            self.midi_output.close()
            return

        if not self.midi_input.is_connected():
            return

        messages = self.midi_input.get_messages()
        for msg in messages:
            # In learn mode, capture CC for mapping
            if self.midi_learn.learn_mode:
                if self.midi_learn.on_cc_received(msg['cc'], msg['channel']):
                    continue  # CC was captured for learning

            # Apply CC to mapped parameters
            affected = self.midi_mapping.process_cc(msg['cc'], msg['value'], msg['channel'])
            if affected:
                self._show_midi_activity(affected)

    # Section label for a parameter id, derived from its prefix.
    _MIDI_SECTION_PREFIXES = (
        ('add_', 'Additive'), ('wave_', 'Waveform'), ('fm_', 'FM'),
        ('motion_', 'Motion'), ('fx_', 'FX'), ('macro_', 'Macro'),
        ('cam_', 'Camera'), ('roi_', 'Camera'), ('global_', 'Tuning'),
        ('mixer_', 'Mixer'), ('preset_', 'Preset'), ('gate_', 'Gate'),
    )
    _MIDI_SIM_PARAMS = frozenset({
        'spacing', 'contrast', 'beam_width', 'center_x', 'center_y',
        'tilt_x', 'tilt_y', 'defocus', 'noise', 'phase', 'anim_speed', 'blend',
    })

    def _midi_section_for(self, param_id):
        """Human-readable section name for a parameter id (or '' if unknown)."""
        # FX params share the 'Mix'/'Rate'/etc labels, so name the specific effect
        # (fx_chorus_mix -> 'FX Chorus') to keep the indicator unambiguous.
        if param_id.startswith('fx_'):
            parts = param_id.split('_')
            if len(parts) >= 2:
                return f"FX {parts[1].capitalize()}"
            return 'FX'
        for prefix, name in self._MIDI_SECTION_PREFIXES:
            if param_id.startswith(prefix):
                return name
        if param_id in self._MIDI_SIM_PARAMS:
            return 'Simulator'
        if param_id in ('line_pos', 'peak_threshold'):
            return 'Analysis'
        return ''

    def _midi_activity_text(self, param_id):
        """Build a 'Section · Name = value' readout for a MIDI-touched parameter."""
        widget = self.midi_mapping._widgets.get(param_id)
        section = self._midi_section_for(param_id)

        # Name: prefer a slider's label, then a checkbox/button's text.
        name = None
        if widget is not None:
            if hasattr(widget, 'label') and hasattr(widget.label, 'text'):
                name = widget.label.text()
            elif hasattr(widget, 'text'):
                try:
                    name = widget.text()
                except Exception:
                    name = None
        if not name:
            # Fall back to the id (strip a known prefix for readability)
            name = param_id
            if section:
                for prefix, _ in self._MIDI_SECTION_PREFIXES:
                    if param_id.startswith(prefix):
                        name = param_id[len(prefix):] or param_id
                        break
            name = name.replace('_', ' ').title()

        # Value: numeric for sliders, On/Off for checkboxes.
        value = None
        if widget is not None:
            if hasattr(widget, 'label') and hasattr(widget, 'value') and hasattr(widget, 'decimals'):
                try:
                    value = f"{widget.value():.{widget.decimals}f}"
                except Exception:
                    value = None
            elif hasattr(widget, 'isChecked'):
                value = "On" if widget.isChecked() else "Off"

        label = f"{section} · {name}" if section else name
        return f"{label} = {value}" if value is not None else label

    def _show_midi_activity(self, affected):
        """Update the global MIDI indicator with every param the CC is driving.

        A single CC can fan out to multiple parameters; list them one per line so
        it's clear exactly what a knob is moving (e.g. reverb + something else).
        """
        if not hasattr(self, 'midi_activity_label') or not affected:
            return
        lines = [self._midi_activity_text(p) for p in affected]
        text = "MIDI: " + lines[0]
        for extra in lines[1:]:
            text += "\n      " + extra  # align continuation lines under the first
        self.midi_activity_label.setText(text)
        # Briefly highlight, then settle back to the idle style so the eye catches it.
        self.midi_activity_label.setStyleSheet(
            "QLabel { background-color: #2d4a3a; color: #8fe0b0; padding: 4px 8px;"
            " border-radius: 4px; font-family: 'Menlo', 'Monaco', 'Courier New';"
            " font-size: 13px; font-weight: bold; }")
        QTimer.singleShot(1000, self._settle_midi_activity)

    def _settle_midi_activity(self):
        """Revert the MIDI indicator to its resting (highlighted-off) style."""
        if hasattr(self, 'midi_activity_label'):
            self.midi_activity_label.setStyleSheet(
                "QLabel { background-color: #1e1e1e; color: #aaaaaa; padding: 4px 8px;"
                " border-radius: 4px; font-family: 'Menlo', 'Monaco', 'Courier New';"
                " font-size: 13px; }")

    # === Session save/load ===

    def _setup_shortcuts(self):
        """Setup keyboard shortcuts."""
        # Cmd+S to save session
        save_shortcut = QShortcut(QKeySequence.StandardKey.Save, self)
        save_shortcut.activated.connect(self._save_session)

        # Cmd+M to toggle MIDI learn mode
        midi_learn_shortcut = QShortcut(QKeySequence("Ctrl+M"), self)
        midi_learn_shortcut.activated.connect(
            lambda: self.midi_learn_btn.setChecked(not self.midi_learn_btn.isChecked())
        )

    def _get_session_path(self):
        """Get path to session file."""
        from pathlib import Path
        session_dir = Path.home() / ".sonifringe"
        session_dir.mkdir(parents=True, exist_ok=True)
        return session_dir / "session.json"

    def _save_session(self):
        """Save current session state."""
        import json

        session = {
            'version': 1,
            # Audio state (from preset manager's capture)
            'audio': self.preset_manager.capture_state(self.mixer, self.audio_engine.effects, self._capture_tuning_state()),
            # Audio device
            'audio_device': self.audio_device_combo.currentData(),
            'audio_device_name': self.audio_device_combo.currentText(),
            # Camera settings
            'camera': {
                'device_id': self.camera.device_id,
                'brightness': self.camera.brightness,
                'contrast': self.camera.contrast,
                'flip_h': self.camera.flip_h,
                'flip_v': self.camera.flip_v,
                'auto_contrast': self.camera.auto_contrast,
                'roi_x': self.camera.roi_x,
                'roi_y': self.camera.roi_y,
                'roi_zoom': self.camera.roi_zoom,
            },
            # Input settings (camera corrections)
            'input': {
                'brightness': self.cam_brightness.value(),
                'contrast': self.cam_contrast.value(),
                'flip_h': self.flip_h_check.isChecked(),
                'flip_v': self.flip_v_check.isChecked(),
                'auto_contrast': self.auto_contrast_check.isChecked(),
            },
            # Preset transition time
            'preset_transition': self.preset_transition_spin.value(),
            # Source blend
            'source_blend': self.blend_slider.value(),
            # Analysis settings
            'analysis': {
                'peak_prominence': self.peak_threshold_slider.value(),
            },
            # Fringe gate envelope
            'gate': {
                'attack_ms': self.gate_attack_slider.value(),
                'release_ms': self.gate_release_slider.value(),
                'sensitivity': self.gate_sensitivity_slider.value(),
            },
            # Simulator settings
            'simulator': {
                'pattern_type': self.pattern_type_combo.currentIndex(),
                'spacing': self.spacing_slider.value(),
                'contrast': self.contrast_slider.value(),
                'beam_width': self.beam_width_slider.value(),
                'center_x': self.center_x_slider.value(),
                'center_y': self.center_y_slider.value(),
                'tilt_x': self.tilt_x_slider.value(),
                'tilt_y': self.tilt_y_slider.value(),
                'defocus': self.defocus_slider.value(),
                'noise': self.noise_slider.value(),
                'phase': self.phase_slider.value(),
                'anim_speed': self.anim_speed_slider.value(),
            },
            # MIDI device
            'midi_port': self.midi_port_combo.currentText() if hasattr(self, 'midi_port_combo') else None,
            'midi_invert_toggles': self.midi_invert_toggles.isChecked() if hasattr(self, 'midi_invert_toggles') else False,
        }

        try:
            # Convert numpy types to native Python
            session = self.preset_manager._convert_to_native(session)
            with open(self._get_session_path(), 'w') as f:
                json.dump(session, f, indent=2)
            print("Session saved")
        except Exception as e:
            print(f"Failed to save session: {e}")

    def _load_session(self):
        """Load session state on startup."""
        import json

        session_path = self._get_session_path()
        if not session_path.exists():
            return

        try:
            with open(session_path, 'r') as f:
                session = json.load(f)

            # Check version
            if session.get('version') != 1:
                print("Session file version mismatch, skipping load")
                return

            # Restore audio device (before starting audio)
            if 'audio_device' in session and session['audio_device'] is not None:
                device_id = session['audio_device']
                # Find and select the device in combo
                for i in range(self.audio_device_combo.count()):
                    if self.audio_device_combo.itemData(i) == device_id:
                        self.audio_device_combo.setCurrentIndex(i)
                        break

            # Restore audio synth state
            if 'audio' in session:
                self.preset_manager.apply_state(self.mixer, session['audio'], self.audio_engine.effects)
                # Restore tuning state (UI-only, not handled by apply_state)
                if 'tuning' in session['audio']:
                    self._apply_tuning_state(session['audio']['tuning'])
                self._sync_ui_from_mixer()

            # Restore input settings (camera corrections)
            if 'input' in session:
                inp = session['input']
                if 'brightness' in inp:
                    self.cam_brightness.setValue(inp['brightness'])
                if 'contrast' in inp:
                    self.cam_contrast.setValue(inp['contrast'])
                if 'flip_h' in inp:
                    self.flip_h_check.setChecked(inp['flip_h'])
                if 'flip_v' in inp:
                    self.flip_v_check.setChecked(inp['flip_v'])
                if 'auto_contrast' in inp:
                    self.auto_contrast_check.setChecked(inp['auto_contrast'])

            # Restore preset transition time
            if 'preset_transition' in session:
                self.preset_transition_spin.setValue(session['preset_transition'])

            # Restore source blend
            if 'source_blend' in session:
                self.blend_slider.setValue(session['source_blend'])

            # Restore analysis settings (set slider + apply directly to be safe)
            if 'analysis' in session:
                analysis = session['analysis']
                if 'peak_prominence' in analysis:
                    self.peak_threshold_slider.setValue(analysis['peak_prominence'])
                    self.analyzer.set_peak_prominence(analysis['peak_prominence'])

            # Restore fringe gate envelope
            if 'gate' in session:
                g = session['gate']
                if 'attack_ms' in g:
                    self.gate_attack_slider.setValue(g['attack_ms'])
                    self.audio_engine.set_gate_attack_ms(g['attack_ms'])
                if 'release_ms' in g:
                    self.gate_release_slider.setValue(g['release_ms'])
                    self.audio_engine.set_gate_release_ms(g['release_ms'])
                if 'sensitivity' in g:
                    self.gate_sensitivity_slider.setValue(g['sensitivity'])
                    self.audio_engine.set_gate_sensitivity(g['sensitivity'])

            # Restore simulator settings
            if 'simulator' in session:
                sim = session['simulator']
                if 'pattern_type' in sim:
                    self.pattern_type_combo.setCurrentIndex(sim['pattern_type'])
                if 'spacing' in sim:
                    self.spacing_slider.setValue(sim['spacing'])
                if 'contrast' in sim:
                    self.contrast_slider.setValue(sim['contrast'])
                if 'beam_width' in sim:
                    self.beam_width_slider.setValue(sim['beam_width'])
                if 'center_x' in sim:
                    self.center_x_slider.setValue(sim['center_x'])
                if 'center_y' in sim:
                    self.center_y_slider.setValue(sim['center_y'])
                if 'tilt_x' in sim:
                    self.tilt_x_slider.setValue(sim['tilt_x'])
                if 'tilt_y' in sim:
                    self.tilt_y_slider.setValue(sim['tilt_y'])
                if 'defocus' in sim:
                    self.defocus_slider.setValue(sim['defocus'])
                if 'noise' in sim:
                    self.noise_slider.setValue(sim['noise'])
                if 'phase' in sim:
                    self.phase_slider.setValue(sim['phase'])
                if 'anim_speed' in sim:
                    self.anim_speed_slider.setValue(sim['anim_speed'])

            # Restore MIDI port selection (don't auto-connect)
            if 'midi_port' in session and session['midi_port'] and hasattr(self, 'midi_port_combo'):
                for i in range(self.midi_port_combo.count()):
                    if self.midi_port_combo.itemText(i) == session['midi_port']:
                        self.midi_port_combo.setCurrentIndex(i)
                        break

            # Restore MIDI invert toggles setting
            if 'midi_invert_toggles' in session and hasattr(self, 'midi_invert_toggles'):
                self.midi_invert_toggles.setChecked(session['midi_invert_toggles'])

            print("Session loaded")

        except Exception as e:
            print(f"Failed to load session: {e}")

    def closeEvent(self, event):
        """Handle window close - save session, stop audio, camera, and MIDI."""
        # Auto-save session on close
        self._save_session()

        self.audio_engine.stop()
        self.camera.stop()
        self.midi_input.stop()
        self.midi_output.close()
        self.timer.stop()
        self.meter_timer.stop()
        self.midi_timer.stop()
        event.accept()
