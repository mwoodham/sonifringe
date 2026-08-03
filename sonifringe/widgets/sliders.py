"""
Custom slider widgets with labels and value display.
Includes MIDI mapping support.
"""

from typing import Optional
from PyQt6.QtWidgets import QWidget, QHBoxLayout, QLabel, QSlider
from PyQt6.QtCore import Qt, pyqtSignal, QTimer, QPropertyAnimation, QEasingCurve
from PyQt6.QtGui import QMouseEvent


class LabeledSlider(QWidget):
    """A slider with label and value display, with MIDI mapping support."""

    valueChanged = pyqtSignal(float)
    midiMappingRequested = pyqtSignal(str)  # param_id - emitted when clicked in learn mode
    midiMappingCleared = pyqtSignal(str)    # param_id - emitted when right-clicked in learn mode
    feedbackNeeded = pyqtSignal(str)        # param_id - emitted when UI change needs MIDI feedback

    def __init__(self, label, min_val, max_val, default, decimals=2,
                 show_label=True, show_value=True, parent=None):
        super().__init__(parent)
        self.decimals = decimals
        self.min_val = min_val
        self.max_val = max_val

        # MIDI mapping state
        self._midi_param_id: Optional[str] = None
        self._companion_label: Optional[QLabel] = None  # external label to tint when mapped
        self._midi_learn_mode = False      # Global learn mode active
        self._midi_awaiting_cc = False     # This widget selected, waiting for CC
        self._midi_mapped = False          # Has a mapping assigned
        self._from_midi = False            # True during MIDI-originated value changes

        # Pulse animation for awaiting state
        self._pulse_timer: Optional[QTimer] = None
        self._pulse_state = 0

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 2, 0, 2)
        layout.setSpacing(8)

        # Label
        self.label = QLabel(label)
        self.label.setMinimumWidth(70)
        if show_label and label:
            layout.addWidget(self.label)

        # Slider
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setMinimum(0)
        self.slider.setMaximum(1000)
        self.slider.setValue(self._value_to_slider(default))
        self.slider.valueChanged.connect(self._on_slider_changed)
        layout.addWidget(self.slider, stretch=1)

        # Value display
        self.value_label = QLabel(self._format_value(default))
        self.value_label.setObjectName("value_label")
        self.value_label.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.value_label.setMinimumWidth(50)
        if show_value:
            layout.addWidget(self.value_label)

        # Set initial MIDI state
        self._update_midi_style()

    def _value_to_slider(self, value):
        """Convert real value to slider position."""
        ratio = (value - self.min_val) / (self.max_val - self.min_val)
        return int(ratio * 1000)

    def _slider_to_value(self, pos):
        """Convert slider position to real value."""
        ratio = pos / 1000.0
        return self.min_val + ratio * (self.max_val - self.min_val)

    def _format_value(self, value):
        """Format value for display."""
        if self.decimals == 0:
            return f"{int(value)}"
        return f"{value:.{self.decimals}f}"

    def _on_slider_changed(self, pos):
        """Handle slider movement."""
        value = self._slider_to_value(pos)
        self.value_label.setText(self._format_value(value))
        self.valueChanged.emit(value)
        # Request MIDI feedback for non-MIDI-originated changes
        if not self._from_midi and self._midi_mapped and self._midi_param_id:
            self.feedbackNeeded.emit(self._midi_param_id)

    def value(self):
        """Get current value."""
        return self._slider_to_value(self.slider.value())

    def setValue(self, value):
        """Set current value."""
        self.slider.setValue(self._value_to_slider(value))

    def setEnabled(self, enabled):
        """Enable or disable the slider with visual feedback."""
        super().setEnabled(enabled)
        self.slider.setEnabled(enabled)
        self.label.setEnabled(enabled)
        self.value_label.setEnabled(enabled)

        # Apply visual feedback for disabled state (dark theme doesn't show it well)
        if enabled:
            self.label.setStyleSheet("")
            self.value_label.setStyleSheet("")
            self.slider.setStyleSheet("")
        else:
            # Dim the text and slider when disabled
            self.label.setStyleSheet("color: #555;")
            self.value_label.setStyleSheet("color: #555;")
            self.slider.setStyleSheet("""
                QSlider::groove:horizontal {
                    background: #333;
                }
                QSlider::handle:horizontal {
                    background: #555;
                }
            """)

    # ─────────────────────────────────────────────────────────────────
    # MIDI Mapping Methods
    # ─────────────────────────────────────────────────────────────────

    def setMidiParamId(self, param_id: str):
        """Set parameter ID for MIDI mapping."""
        self._midi_param_id = param_id

    def setCompanionLabel(self, label):
        """Attach an external label that should tint blue when this control is mapped."""
        self._companion_label = label
        self._update_midi_style()

    def getMidiParamId(self) -> Optional[str]:
        """Get the parameter ID."""
        return self._midi_param_id

    def setMidiLearnMode(self, active: bool):
        """Enable/disable global MIDI learn mode."""
        self._midi_learn_mode = active
        self._update_midi_style()

        if active:
            self.setCursor(Qt.CursorShape.PointingHandCursor)
        else:
            self.setCursor(Qt.CursorShape.ArrowCursor)
            # Clear awaiting state when exiting learn mode
            if self._midi_awaiting_cc:
                self._midi_awaiting_cc = False
                self._stop_pulse_animation()
                self._update_midi_style()

    def setMidiAwaitingCC(self, awaiting: bool):
        """Set whether this widget is waiting for CC input."""
        self._midi_awaiting_cc = awaiting

        if awaiting:
            self._start_pulse_animation()
        else:
            self._stop_pulse_animation()
            self._update_midi_style()

    def setMidiMapped(self, mapped: bool):
        """Set whether this widget has a MIDI mapping."""
        self._midi_mapped = mapped
        self._update_midi_style()

    def isMidiMapped(self) -> bool:
        """Check if this widget has a MIDI mapping."""
        return self._midi_mapped

    def setMidiValue(self, midi_value: int):
        """
        Apply MIDI CC value (0-127) to slider.
        Uses signal blocking to prevent feedback loops.
        Respects enabled state - MIDI is ignored when widget is disabled.
        """
        # Don't apply MIDI if widget is disabled
        if not self.isEnabled():
            return

        # Map MIDI 0-127 to parameter range
        normalized = midi_value / 127.0
        value = self.min_val + normalized * (self.max_val - self.min_val)

        # Set flag to suppress MIDI output feedback
        self._from_midi = True

        # Block signals to prevent feedback loop
        self.slider.blockSignals(True)
        self.setValue(value)
        self.slider.blockSignals(False)

        # Update value label
        self.value_label.setText(self._format_value(value))

        # Emit valueChanged once for synth update
        self.valueChanged.emit(value)

        self._from_midi = False

    def _update_midi_style(self):
        """Update visual style based on MIDI state."""
        if self._midi_awaiting_cc:
            # Pulsing border - waiting for CC (handled by animation)
            pass  # Animation handles this
        elif self._midi_mapped:
            # Mapped: tint the value text (and any companion label) blue (no
            # border/padding, so layout and column alignment stay put).
            self.setStyleSheet("")
            self.value_label.setStyleSheet("color: #5a9bd8; font-weight: bold;")
            if self._companion_label is not None:
                self._companion_label.setStyleSheet("color: #5a9bd8; font-weight: bold;")
        elif self._midi_learn_mode:
            # Clickable state - dashed border
            self.value_label.setStyleSheet("")
            if self._companion_label is not None:
                self._companion_label.setStyleSheet("")
            self.setStyleSheet("border: 1px dashed #888888; border-radius: 4px; padding: 2px;")
        else:
            # Normal state - clear any custom styling
            self.value_label.setStyleSheet("")
            if self._companion_label is not None:
                self._companion_label.setStyleSheet("")
            self.setStyleSheet("")

    def _start_pulse_animation(self):
        """Start pulsing animation for awaiting state."""
        if self._pulse_timer is None:
            self._pulse_timer = QTimer(self)
            self._pulse_timer.timeout.connect(self._update_pulse)
        self._pulse_state = 0
        self._pulse_timer.start(50)  # 20 fps pulse

    def _stop_pulse_animation(self):
        """Stop pulsing animation."""
        if self._pulse_timer is not None:
            self._pulse_timer.stop()
        self._pulse_state = 0
        # Clear the animated stylesheet
        self.setStyleSheet("")

    def _update_pulse(self):
        """Update pulse animation state."""
        import math
        self._pulse_state = (self._pulse_state + 1) % 40  # 2 second cycle
        # Pulse opacity between 0.3 and 1.0
        opacity = 0.3 + 0.7 * (0.5 + 0.5 * math.sin(self._pulse_state * math.pi / 20))
        # Update border color with opacity - apply directly without selector
        r, g, b = 74, 159, 255  # Blue color
        self.setStyleSheet(
            f"border: 2px solid rgba({r}, {g}, {b}, {opacity}); "
            f"border-radius: 4px; "
            f"background-color: rgba({r}, {g}, {b}, {opacity * 0.1});"
        )

    def mousePressEvent(self, event: QMouseEvent):
        """Handle mouse press for MIDI learn mode."""
        if self._midi_learn_mode and self._midi_param_id:
            if event.button() == Qt.MouseButton.RightButton:
                # Right-click clears mapping
                self.midiMappingCleared.emit(self._midi_param_id)
                event.accept()
                return
            elif event.button() == Qt.MouseButton.LeftButton:
                # Left-click selects for mapping
                self.midiMappingRequested.emit(self._midi_param_id)
                event.accept()
                return

        super().mousePressEvent(event)
