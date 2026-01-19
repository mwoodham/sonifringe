"""
SoniFringe Dark Theme Stylesheet
Minimal, dark UI for performance visibility.
"""

from PyQt6.QtGui import QPalette, QColor

DARK_STYLESHEET = """
QMainWindow, QWidget {
    background-color: #1a1a1a;
    color: #e0e0e0;
    font-family: -apple-system, 'SF Pro Display', 'Helvetica Neue', sans-serif;
}

QGroupBox {
    border: 1px solid #333333;
    border-radius: 4px;
    margin-top: 12px;
    padding-top: 8px;
    font-weight: bold;
    color: #888888;
}

QGroupBox::title {
    subcontrol-origin: margin;
    left: 10px;
    padding: 0 5px;
}

QSlider::groove:horizontal {
    border: none;
    height: 4px;
    background: #333333;
    border-radius: 2px;
}

QSlider::handle:horizontal {
    background: #606060;
    border: none;
    width: 16px;
    height: 16px;
    margin: -6px 0;
    border-radius: 8px;
}

QSlider::handle:horizontal:hover {
    background: #808080;
}

QSlider::sub-page:horizontal {
    background: #4a6a8a;
    border-radius: 2px;
}

QLabel {
    color: #b0b0b0;
}

QLabel#value_label {
    color: #6a8aaa;
    font-family: 'Menlo', 'Monaco', 'Courier New';
    min-width: 50px;
}

QComboBox {
    background-color: #2a2a2a;
    border: 1px solid #404040;
    border-radius: 3px;
    padding: 4px 8px;
    color: #e0e0e0;
}

QComboBox::drop-down {
    border: none;
    width: 20px;
}

QComboBox::down-arrow {
    border: none;
}

QComboBox QAbstractItemView {
    background-color: #2a2a2a;
    border: 1px solid #404040;
    selection-background-color: #4a6a8a;
}

QCheckBox {
    color: #b0b0b0;
    spacing: 8px;
}

QCheckBox::indicator {
    width: 16px;
    height: 16px;
    border-radius: 3px;
    border: 1px solid #404040;
    background-color: #2a2a2a;
}

QCheckBox::indicator:checked {
    background-color: #4a6a8a;
    border-color: #4a6a8a;
}

QPushButton {
    background-color: #2a2a2a;
    border: 1px solid #404040;
    border-radius: 4px;
    padding: 6px 16px;
    color: #e0e0e0;
}

QPushButton:hover {
    background-color: #3a3a3a;
    border-color: #505050;
}

QPushButton:pressed {
    background-color: #4a6a8a;
}

QPushButton:checked {
    background-color: #4a6a8a;
    border-color: #5a7a9a;
}

QSpinBox, QDoubleSpinBox {
    background-color: #2a2a2a;
    border: 1px solid #404040;
    border-radius: 3px;
    padding: 2px 6px;
    color: #e0e0e0;
}

QTabWidget::pane {
    border: 1px solid #333333;
    border-radius: 4px;
    background-color: #1a1a1a;
}

QTabBar::tab {
    background-color: #252525;
    border: 1px solid #333333;
    border-bottom: none;
    border-top-left-radius: 4px;
    border-top-right-radius: 4px;
    padding: 6px 16px;
    color: #808080;
}

QTabBar::tab:selected {
    background-color: #1a1a1a;
    color: #e0e0e0;
    border-bottom: 1px solid #1a1a1a;
}

QTabBar::tab:hover:!selected {
    background-color: #2a2a2a;
}

QFrame#pattern_frame {
    background-color: #000000;
    border: 1px solid #333333;
    border-radius: 4px;
}

QFrame#line_frame {
    background-color: #0a0a0a;
    border: 1px solid #333333;
    border-radius: 4px;
}

QFrame#fft_frame {
    background-color: #0a0a0a;
    border: 1px solid #333333;
    border-radius: 4px;
}

QSplitter::handle {
    background-color: #333333;
}

QSplitter::handle:horizontal {
    width: 2px;
}

QSplitter::handle:vertical {
    height: 2px;
}

QScrollBar:vertical {
    background-color: #1a1a1a;
    width: 12px;
    border: none;
}

QScrollBar::handle:vertical {
    background-color: #404040;
    border-radius: 4px;
    min-height: 20px;
    margin: 2px;
}

QScrollBar::handle:vertical:hover {
    background-color: #505050;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}

/* ─────────────────────────────────────────────────────────────────
   MIDI Mapping Styles
   ───────────────────────────────────────────────────────────────── */

/* MIDI Learn Mode - Widgets become clickable */
LabeledSlider[midiState="learnable"] {
    border: 1px dashed #555555;
    border-radius: 4px;
    padding: 2px;
}

/* MIDI Awaiting CC - Pulsing border (animation handled in code) */
LabeledSlider[midiState="awaiting"] {
    border: 2px solid #4a9fff;
    border-radius: 4px;
    background-color: rgba(74, 159, 255, 0.1);
}

/* MIDI Mapped - Subtle left border indicator */
LabeledSlider[midiState="mapped"] {
    border-left: 3px solid #6a8aaa;
    padding-left: 4px;
}

/* Normal state - no special styling */
LabeledSlider[midiState="normal"] {
    border: none;
}

/* MIDI Learn button active state */
QPushButton#midiLearnBtn {
    min-width: 100px;
}

QPushButton#midiLearnBtn:checked {
    background-color: #4a9fff;
    border-color: #5aafff;
    color: white;
    font-weight: bold;
}

QPushButton#midiLearnBtn:checked:hover {
    background-color: #5aafff;
}

/* MIDI status label */
QLabel#midiStatus {
    color: #888888;
    font-style: italic;
}

QLabel#midiStatus[connected="true"] {
    color: #6a8aaa;
    font-style: normal;
}
"""


def get_dark_palette():
    """Create a dark color palette for the application."""
    palette = QPalette()
    palette.setColor(QPalette.ColorRole.Window, QColor(26, 26, 26))
    palette.setColor(QPalette.ColorRole.WindowText, QColor(224, 224, 224))
    palette.setColor(QPalette.ColorRole.Base, QColor(42, 42, 42))
    palette.setColor(QPalette.ColorRole.AlternateBase, QColor(35, 35, 35))
    palette.setColor(QPalette.ColorRole.Text, QColor(224, 224, 224))
    palette.setColor(QPalette.ColorRole.Button, QColor(42, 42, 42))
    palette.setColor(QPalette.ColorRole.ButtonText, QColor(224, 224, 224))
    palette.setColor(QPalette.ColorRole.Highlight, QColor(74, 106, 138))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor(255, 255, 255))
    return palette
