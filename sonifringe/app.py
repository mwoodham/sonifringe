"""
SoniFringe Main Application Window
"""

import numpy as np
import cv2
from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QGroupBox, QTabWidget, QFrame, QSplitter,
    QComboBox, QCheckBox, QPushButton, QScrollArea, QDoubleSpinBox
)
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QIcon, QShortcut, QKeySequence

from .generator import InterferenceGenerator
from .analysis import FFTAnalyzer
from .audio import AudioEngine, Mixer, PresetManager
from .capture import CameraCapture
from .midi import MidiInputThread, MidiMappingManager, MidiLearnController
from .widgets import (
    LabeledSlider, PatternDisplay, LineProfileDisplay,
    FFTDisplay, MixerWidget, MidiCheckBox
)


class SoniFringeWindow(QMainWindow):
    """Main application window for SoniFringe."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("SoniFringe - Interferometer Sonification")
        self.setMinimumSize(1200, 800)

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
        self.midi_mapping = MidiMappingManager()
        self.midi_learn = MidiLearnController(self.midi_mapping)

        # Initialize camera capture
        self.camera = CameraCapture()
        self.source_blend = 0.0  # 0 = simulator, 1 = camera

        # Animation state
        self.animating = False
        self.animation_speed = 0.05

        # Previous line for motion detection
        self._prev_line = None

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
        main_layout.setContentsMargins(8, 8, 8, 8)
        main_layout.setSpacing(8)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        main_layout.addWidget(splitter)

        # Left side - Pattern display
        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(8)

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
        line_label.setStyleSheet("color: #666666; font-size: 10px;")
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
        fft_label.setStyleSheet("color: #666666; font-size: 10px;")
        fft_layout.addWidget(fft_label)

        self.fft_display = FFTDisplay()
        fft_layout.addWidget(self.fft_display)
        left_layout.addWidget(fft_frame)

        splitter.addWidget(left_widget)

        # Right side - Controls
        right_widget = QWidget()
        right_widget.setMaximumWidth(420)
        right_layout = QVBoxLayout(right_widget)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(8)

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
        splitter.setSizes([800, 420])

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

        self.cam_contrast = LabeledSlider("Contrast", 0.5, 2.0, 1.0)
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
            "Enable MIDI Learn mode.\n"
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

        # 8 preset buttons in a row
        preset_btn_row = QHBoxLayout()
        preset_btn_row.setSpacing(6)
        self.preset_buttons = []
        for i in range(8):
            btn = QPushButton(str(i + 1))
            btn.setMinimumWidth(32)
            btn.setMinimumHeight(28)
            btn.setCheckable(False)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda checked, idx=i: self._on_preset_clicked(idx))
            self.preset_buttons.append(btn)
            preset_btn_row.addWidget(btn)
        presets_layout.addLayout(preset_btn_row)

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

        # Additive sync row
        add_sync_row = QHBoxLayout()
        self.add_sync_check = QCheckBox("Additive")
        self.add_sync_check.setToolTip("Lock Additive synth to harmonic mode based on global fundamental.")
        self.add_sync_check.toggled.connect(self._on_tuning_sync_changed)
        add_sync_row.addWidget(self.add_sync_check)
        add_sync_row.addSpacing(12)
        self.add_sync_oct_label = QLabel("Oct:")
        add_sync_row.addWidget(self.add_sync_oct_label)
        self.add_sync_octave = QComboBox()
        self.add_sync_octave.addItems(["-3", "-2", "-1", "0", "+1", "+2", "+3"])
        self.add_sync_octave.setCurrentIndex(3)  # Default to 0
        self.add_sync_octave.setToolTip("Octave offset from fundamental.")
        self.add_sync_octave.currentIndexChanged.connect(self._on_tuning_sync_changed)
        add_sync_row.addWidget(self.add_sync_octave)
        add_sync_row.addSpacing(8)
        self.add_sync_detune_label = QLabel("Detune:")
        add_sync_row.addWidget(self.add_sync_detune_label)
        self.add_sync_detune = LabeledSlider("", -100, 100, 0, decimals=0, show_label=False, show_value=True)
        self.add_sync_detune.setToolTip("Fine detune in cents (-100 to +100).\n±100 cents = ±1 semitone.")
        self.add_sync_detune.setFixedWidth(120)
        self.add_sync_detune.valueChanged.connect(self._on_tuning_sync_changed)
        add_sync_row.addWidget(self.add_sync_detune)
        add_sync_row.addStretch()
        tuning_layout.addLayout(add_sync_row)

        # Waveform sync row
        wave_sync_row = QHBoxLayout()
        self.wave_sync_check = QCheckBox("Waveform")
        self.wave_sync_check.setToolTip("Lock Waveform synth frequency to global fundamental.")
        self.wave_sync_check.toggled.connect(self._on_tuning_sync_changed)
        wave_sync_row.addWidget(self.wave_sync_check)
        wave_sync_row.addSpacing(12)
        self.wave_sync_oct_label = QLabel("Oct:")
        wave_sync_row.addWidget(self.wave_sync_oct_label)
        self.wave_sync_octave = QComboBox()
        self.wave_sync_octave.addItems(["-3", "-2", "-1", "0", "+1", "+2", "+3"])
        self.wave_sync_octave.setCurrentIndex(3)
        self.wave_sync_octave.setToolTip("Octave offset from fundamental.")
        self.wave_sync_octave.currentIndexChanged.connect(self._on_tuning_sync_changed)
        wave_sync_row.addWidget(self.wave_sync_octave)
        wave_sync_row.addSpacing(8)
        self.wave_sync_detune_label = QLabel("Detune:")
        wave_sync_row.addWidget(self.wave_sync_detune_label)
        self.wave_sync_detune = LabeledSlider("", -100, 100, 0, decimals=0, show_label=False, show_value=True)
        self.wave_sync_detune.setToolTip("Fine detune in cents (-100 to +100).\n±100 cents = ±1 semitone.")
        self.wave_sync_detune.setFixedWidth(120)
        self.wave_sync_detune.valueChanged.connect(self._on_tuning_sync_changed)
        wave_sync_row.addWidget(self.wave_sync_detune)
        wave_sync_row.addStretch()
        tuning_layout.addLayout(wave_sync_row)

        # FM sync row
        fm_sync_row = QHBoxLayout()
        self.fm_sync_check = QCheckBox("FM")
        self.fm_sync_check.setToolTip("Lock FM carrier frequency to global fundamental.")
        self.fm_sync_check.toggled.connect(self._on_tuning_sync_changed)
        fm_sync_row.addWidget(self.fm_sync_check)
        fm_sync_row.addSpacing(12)
        self.fm_sync_oct_label = QLabel("Oct:")
        fm_sync_row.addWidget(self.fm_sync_oct_label)
        self.fm_sync_octave = QComboBox()
        self.fm_sync_octave.addItems(["-3", "-2", "-1", "0", "+1", "+2", "+3"])
        self.fm_sync_octave.setCurrentIndex(3)
        self.fm_sync_octave.setToolTip("Octave offset from fundamental.")
        self.fm_sync_octave.currentIndexChanged.connect(self._on_tuning_sync_changed)
        fm_sync_row.addWidget(self.fm_sync_octave)
        fm_sync_row.addSpacing(8)
        self.fm_sync_detune_label = QLabel("Detune:")
        fm_sync_row.addWidget(self.fm_sync_detune_label)
        self.fm_sync_detune = LabeledSlider("", -100, 100, 0, decimals=0, show_label=False, show_value=True)
        self.fm_sync_detune.setToolTip("Fine detune in cents (-100 to +100).\n±100 cents = ±1 semitone.")
        self.fm_sync_detune.setFixedWidth(120)
        self.fm_sync_detune.valueChanged.connect(self._on_tuning_sync_changed)
        fm_sync_row.addWidget(self.fm_sync_detune)
        fm_sync_row.addStretch()
        tuning_layout.addLayout(fm_sync_row)

        # Motion sync row
        motion_sync_row = QHBoxLayout()
        self.motion_sync_check = QCheckBox("Motion")
        self.motion_sync_check.setToolTip("Lock Motion pulse pitch to global fundamental.")
        self.motion_sync_check.toggled.connect(self._on_tuning_sync_changed)
        motion_sync_row.addWidget(self.motion_sync_check)
        motion_sync_row.addSpacing(12)
        self.motion_sync_oct_label = QLabel("Oct:")
        motion_sync_row.addWidget(self.motion_sync_oct_label)
        self.motion_sync_octave = QComboBox()
        self.motion_sync_octave.addItems(["-3", "-2", "-1", "0", "+1", "+2", "+3"])
        self.motion_sync_octave.setCurrentIndex(3)
        self.motion_sync_octave.setToolTip("Octave offset from fundamental.")
        self.motion_sync_octave.currentIndexChanged.connect(self._on_tuning_sync_changed)
        motion_sync_row.addWidget(self.motion_sync_octave)
        motion_sync_row.addSpacing(8)
        self.motion_sync_detune_label = QLabel("Detune:")
        motion_sync_row.addWidget(self.motion_sync_detune_label)
        self.motion_sync_detune = LabeledSlider("", -100, 100, 0, decimals=0, show_label=False, show_value=True)
        self.motion_sync_detune.setToolTip("Fine detune in cents (-100 to +100).\n±100 cents = ±1 semitone.")
        self.motion_sync_detune.setFixedWidth(120)
        self.motion_sync_detune.valueChanged.connect(self._on_tuning_sync_changed)
        motion_sync_row.addWidget(self.motion_sync_detune)
        motion_sync_row.addStretch()
        tuning_layout.addLayout(motion_sync_row)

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
        self.add_harmonic = QCheckBox("Harmonic Mode")
        self.add_harmonic.setToolTip("Lock oscillators to harmonic series.\n"
                                     "Creates pitched, musical tones instead of\n"
                                     "noise-like textures from arbitrary frequencies.")
        self.add_harmonic.toggled.connect(self._on_add_harmonic_changed)
        layout.addWidget(self.add_harmonic)

        self.add_fundamental = LabeledSlider("Fundamental", 50, 400, 110, decimals=0)
        self.add_fundamental.setToolTip("Base frequency when in Harmonic Mode (Hz).\n"
                                        "All oscillators become multiples of this pitch.\n"
                                        "110 Hz = A2, a good starting point.")
        self.add_fundamental.valueChanged.connect(
            lambda v: self.mixer.get_synth('additive').set_fundamental(v))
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

        self.fm_carrier = LabeledSlider("Carrier Freq", 50, 800, 220, decimals=0)
        self.fm_carrier.setToolTip("Base pitch of the FM sound (Hz).\n"
                                   "220 Hz = A3, a good middle ground.")
        self.fm_carrier.valueChanged.connect(
            lambda v: self.mixer.get_synth('fm').set_carrier_freq(v))
        layout.addWidget(self.fm_carrier)

        self.fm_ratio = LabeledSlider("Mod Ratio", 0.5, 8, 2.0, decimals=1)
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
        self.fm_op2_enabled = QCheckBox("Enable Operator 2")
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
        self.motion_pitch.valueChanged.connect(
            lambda v: self.mixer.get_synth('motion').set_pitch(v))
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

    # === Preset callbacks ===

    def _on_preset_clicked(self, index):
        """Handle preset button click."""
        if self._preset_save_mode:
            # Save current state to preset
            self.preset_manager.save_preset(index, self.mixer)
            # Auto-disable save mode after saving
            self._preset_save_mode = False
            self.preset_save_mode_btn.setChecked(False)
            self._update_preset_buttons()
        else:
            # Recall preset
            if self.preset_manager.has_preset(index):
                self.preset_manager.recall_preset(index, self.mixer)
                self._update_preset_buttons()
                # Update all UI sliders to match the new preset values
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
            if self.preset_manager.is_interpolating():
                self.preset_manager.update_interpolation(self.mixer, delta)
                # Update UI to reflect interpolated values
                self._sync_ui_from_mixer()
        self._last_update_time = now

    def _sync_ui_from_mixer(self):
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
            # Intuitive mapping checkboxes
            self.add_pitch_spacing.setChecked(add_synth.pitch_follows_spacing)
            self.add_contrast_brightness.setChecked(add_synth.contrast_to_brightness)
            # Pitch range sliders
            self.add_pitch_min.setValue(add_synth._pitch_min)
            self.add_pitch_max.setValue(add_synth._pitch_max)
            # Update UI state based on checkboxes
            self._on_pitch_spacing_changed(add_synth.pitch_follows_spacing)
            self._on_contrast_brightness_changed(add_synth.contrast_to_brightness)

            # Update waveform synth sliders (use target values for smoothed params)
            wave_synth = self.mixer.get_synth('waveform')
            self.wave_octave.setValue(int(wave_synth.octave))
            self.wave_brightness.setValue(wave_synth._target_brightness)
            self.wave_smoothing.setValue(wave_synth.smoothing)
            self.wave_cycles.setValue(wave_synth._target_harmonics)
            self.wave_morph_rate.setValue(wave_synth.morph_rate)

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
            # Intuitive mapping checkbox
            self.fm_pitch_spacing.setChecked(fm_synth.pitch_follows_spacing)
            self._on_fm_pitch_spacing_changed(fm_synth.pitch_follows_spacing)

            # Update motion synth sliders (use target values for smoothed params)
            motion_synth = self.mixer.get_synth('motion')
            self.motion_intensity.setValue(motion_synth._target_intensity)
            self.motion_threshold.setValue(motion_synth.motion_threshold)
            self.motion_pitch.setValue(motion_synth._target_pulse_freq_audio)
            self.motion_attack.setValue(motion_synth.attack)
            self.motion_waveform.setCurrentText(motion_synth.waveform)
            self.motion_noise.setCurrentText(motion_synth.noise_type)
            self.motion_mod_amount.setValue(self.mixer.motion_mod_amount)
        finally:
            self._block_synth_signals(False)

    def _block_synth_signals(self, block):
        """Block or unblock signals from synth parameter widgets."""
        widgets = [
            # Additive
            self.add_freq_min, self.add_freq_max, self.add_brightness,
            self.add_tilt, self.add_smoothing, self.add_spread,
            self.add_waveform, self.add_harmonic, self.add_fundamental,
            self.add_pitch_spacing, self.add_contrast_brightness,
            self.add_pitch_min, self.add_pitch_max,
            # Waveform
            self.wave_octave, self.wave_brightness, self.wave_smoothing,
            self.wave_cycles, self.wave_morph_rate,
            # FM
            self.fm_ratio, self.fm_depth, self.fm_feedback,
            self.fm_mod_waveform, self.fm_carrier_waveform, self.fm_op2_enabled,
            self.fm_op2_ratio, self.fm_op2_amount, self.fm_pitch_spacing,
            # Motion
            self.motion_intensity, self.motion_threshold, self.motion_pitch,
            self.motion_attack, self.motion_waveform, self.motion_noise,
            self.motion_mod_amount,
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
        """Handle line position change."""
        self.pattern_display.set_line_position(value)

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

        # Generate simulator pattern
        sim_pattern = self.generator.generate()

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

        # Extract and display line
        line_pos = self.line_pos_slider.value()
        line = self.generator.get_line(pattern, line_pos)
        self.line_display.update_line(line)

        # Perform FFT analysis
        fft_result = self.analyzer.analyze(line)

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

    # ─────────────────────────────────────────────────────────────────
    # Global Tuning Methods
    # ─────────────────────────────────────────────────────────────────

    def _on_add_freq_changed(self, value):
        """Handle additive frequency slider change - auto-disable sync."""
        # Apply the frequency range
        self.mixer.get_synth('additive').set_frequency_range(
            self.add_freq_min.value(), self.add_freq_max.value())
        # Auto-disable sync if enabled (user is manually overriding)
        if self.add_sync_check.isChecked():
            self.add_sync_check.blockSignals(True)
            self.add_sync_check.setChecked(False)
            self.add_sync_check.blockSignals(False)
            # Also disable harmonic mode
            self.mixer.get_synth('additive').set_harmonic_mode(False)
            self.add_harmonic.blockSignals(True)
            self.add_harmonic.setChecked(False)
            self.add_harmonic.blockSignals(False)

    def _on_add_harmonic_changed(self, checked):
        """Handle harmonic mode checkbox change - auto-disable sync if unchecked."""
        self.mixer.get_synth('additive').set_harmonic_mode(checked, self.add_fundamental.value())
        # If user manually unchecks harmonic mode, also disable sync
        if not checked and self.add_sync_check.isChecked():
            self.add_sync_check.blockSignals(True)
            self.add_sync_check.setChecked(False)
            self.add_sync_check.blockSignals(False)
        # Harmonic mode bypasses min/max freq range - grey them out
        # But only if pitch-follows-spacing isn't already controlling them
        if not self.add_pitch_spacing.isChecked():
            self.add_freq_min.setEnabled(not checked)
            self.add_freq_max.setEnabled(not checked)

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
            # Also disable min/max freq sliders (pitch is controlled by spacing)
            self.add_freq_min.setEnabled(False)
            self.add_freq_max.setEnabled(False)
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
            # Re-enable harmonic mode checkbox (unchecked since spacing->pitch disabled it)
            self.add_harmonic.blockSignals(True)
            self.add_harmonic.setChecked(False)
            self.add_harmonic.blockSignals(False)
            self.add_harmonic.setEnabled(True)
            # Re-enable freq controls (harmonic mode is now off)
            self.add_freq_min.setEnabled(True)
            self.add_freq_max.setEnabled(True)
            # Disable pitch range controls (not in spacing mode)
            self.add_pitch_range_label.setStyleSheet("color: #555; font-size: 11px;")
            self.add_pitch_min.setEnabled(False)
            self.add_pitch_max.setEnabled(False)

    def _on_contrast_brightness_changed(self, checked):
        """Handle additive contrast-to-brightness toggle."""
        if checked:
            # Disable manual brightness control (Qt greys it out automatically)
            self.add_brightness.setEnabled(False)
        else:
            self.add_brightness.setEnabled(True)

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
            octave = self.add_sync_octave.currentIndex() - 3  # Convert 0-6 to -3 to +3
            cents = self.add_sync_detune.value()
            detuned_fundamental = detune_freq(fundamental, cents)
            add_synth.sync_to_fundamental(detuned_fundamental, octave)
            # Update UI to reflect harmonic mode is now on
            self.add_harmonic.blockSignals(True)
            self.add_harmonic.setChecked(True)
            self.add_harmonic.blockSignals(False)
        else:
            add_synth.unsync()

        # Waveform synth
        wave_synth = self.mixer.get_synth('waveform')
        if self.wave_sync_check.isChecked():
            octave = self.wave_sync_octave.currentIndex() - 3
            cents = self.wave_sync_detune.value()
            detuned_fundamental = detune_freq(fundamental, cents)
            wave_synth.sync_to_fundamental(detuned_fundamental, octave)
        else:
            wave_synth.unsync()

        # FM synth
        fm_synth = self.mixer.get_synth('fm')
        if self.fm_sync_check.isChecked():
            octave = self.fm_sync_octave.currentIndex() - 3
            cents = self.fm_sync_detune.value()
            detuned_fundamental = detune_freq(fundamental, cents)
            fm_synth.sync_to_fundamental(detuned_fundamental, octave)
        else:
            fm_synth.unsync()

        # Motion synth
        motion_synth = self.mixer.get_synth('motion')
        if self.motion_sync_check.isChecked():
            octave = self.motion_sync_octave.currentIndex() - 3
            cents = self.motion_sync_detune.value()
            detuned_fundamental = detune_freq(fundamental, cents)
            motion_synth.sync_to_fundamental(detuned_fundamental, octave)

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
        if self.source_blend < 0.5:
            self.status_source.setText("Source: Simulator")
        else:
            self.status_source.setText("Source: Camera")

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

            # Waveform synth
            'wave_octave': self.wave_octave,
            'wave_brightness': self.wave_brightness,
            'wave_smoothing': self.wave_smoothing,
            'wave_cycles': self.wave_cycles,
            'wave_morph_rate': self.wave_morph_rate,

            # FM synth
            'fm_carrier': self.fm_carrier,
            'fm_ratio': self.fm_ratio,
            'fm_depth': self.fm_depth,
            'fm_feedback': self.fm_feedback,
            'fm_chaos': self.fm_chaos,
            'fm_op2_ratio': self.fm_op2_ratio,
            'fm_op2_amount': self.fm_op2_amount,
            'fm_pitch_spacing': self.fm_pitch_spacing,

            # Motion synth
            'motion_intensity': self.motion_intensity,
            'motion_threshold': self.motion_threshold,
            'motion_pitch': self.motion_pitch,
            'motion_decay': self.motion_decay,
            'motion_attack': self.motion_attack,
            'motion_mod_amount': self.motion_mod_amount,

            # Global tuning
            'global_fundamental': self.global_fundamental,
            'add_sync_detune': self.add_sync_detune,
            'wave_sync_detune': self.wave_sync_detune,
            'fm_sync_detune': self.fm_sync_detune,
            'motion_sync_detune': self.motion_sync_detune,
        }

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
                else:
                    self.midi_status.setText(f"Error: {self.midi_input.last_error}")
                    self.midi_connect_btn.setChecked(False)
            else:
                self.midi_connect_btn.setChecked(False)
        else:
            self.midi_input.stop()
            self.midi_status.setText("Disconnected")
            self.midi_status.setProperty("connected", False)

        # Refresh status label style
        self.midi_status.style().unpolish(self.midi_status)
        self.midi_status.style().polish(self.midi_status)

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
        if not self.midi_input.is_connected():
            return

        messages = self.midi_input.get_messages()
        for msg in messages:
            # In learn mode, capture CC for mapping
            if self.midi_learn.learn_mode:
                if self.midi_learn.on_cc_received(msg['cc'], msg['channel']):
                    continue  # CC was captured for learning

            # Apply CC to mapped parameters
            self.midi_mapping.process_cc(msg['cc'], msg['value'], msg['channel'])

    # === Session save/load ===

    def _setup_shortcuts(self):
        """Setup keyboard shortcuts."""
        # Cmd+S to save session
        save_shortcut = QShortcut(QKeySequence.StandardKey.Save, self)
        save_shortcut.activated.connect(self._save_session)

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
            'audio': self.preset_manager.capture_state(self.mixer),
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
                'flip_h': self.flip_h_cb.isChecked(),
                'flip_v': self.flip_v_cb.isChecked(),
                'auto_contrast': self.auto_contrast_cb.isChecked(),
            },
            # Preset transition time
            'preset_transition': self.preset_transition_spin.value(),
            # Source blend
            'source_blend': self.blend_slider.value(),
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
                self.preset_manager.apply_state(self.mixer, session['audio'])
                self._sync_ui_from_mixer()

            # Restore input settings (camera corrections)
            if 'input' in session:
                inp = session['input']
                if 'brightness' in inp:
                    self.cam_brightness.setValue(inp['brightness'])
                if 'contrast' in inp:
                    self.cam_contrast.setValue(inp['contrast'])
                if 'flip_h' in inp:
                    self.flip_h_cb.setChecked(inp['flip_h'])
                if 'flip_v' in inp:
                    self.flip_v_cb.setChecked(inp['flip_v'])
                if 'auto_contrast' in inp:
                    self.auto_contrast_cb.setChecked(inp['auto_contrast'])

            # Restore preset transition time
            if 'preset_transition' in session:
                self.preset_transition_spin.setValue(session['preset_transition'])

            # Restore source blend
            if 'source_blend' in session:
                self.blend_slider.setValue(session['source_blend'])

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
        self.timer.stop()
        self.meter_timer.stop()
        self.midi_timer.stop()
        event.accept()
