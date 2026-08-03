"""
MIDI-enabled Checkbox and Button
Adds MIDI learn support to checkboxes and buttons for toggle/trigger control.
"""

from PyQt6.QtWidgets import QCheckBox, QPushButton
from PyQt6.QtCore import pyqtSignal, Qt


class MidiCheckBox(QCheckBox):
    """
    A checkbox with MIDI learn support.
    CC value > 64 = ON, <= 64 = OFF (or inverted if midi_invert is True).
    """

    # Signals for MIDI learn
    midiMappingRequested = pyqtSignal(str)  # Emitted when clicked in learn mode
    midiMappingCleared = pyqtSignal(str)    # Emitted on right-click in learn mode
    feedbackNeeded = pyqtSignal(str)        # Emitted when UI change needs MIDI feedback

    # Class-level invert setting (affects all MidiCheckBoxes)
    _global_invert = False

    @classmethod
    def set_global_invert(cls, invert: bool):
        """Set global invert for all MidiCheckBox instances."""
        cls._global_invert = invert

    def __init__(self, text="", parent=None):
        super().__init__(text, parent)

        # MIDI state
        self._midi_param_id = None
        self._midi_learn_mode = False
        self._midi_awaiting_cc = False
        self._midi_mapped = False
        self._from_midi = False

        # Store original stylesheet
        self._original_style = ""

        # Emit feedback on user-driven toggle
        self.toggled.connect(self._on_toggled)

    def _on_toggled(self, checked):
        """Emit feedback signal when toggled by user (not MIDI)."""
        if not self._from_midi and self._midi_mapped and self._midi_param_id:
            self.feedbackNeeded.emit(self._midi_param_id)

    def setMidiParamId(self, param_id):
        """Set the parameter ID for MIDI mapping."""
        self._midi_param_id = param_id

    def getMidiParamId(self):
        """Get the parameter ID."""
        return self._midi_param_id

    def setMidiLearnMode(self, active):
        """Enable/disable MIDI learn mode."""
        self._midi_learn_mode = active
        self._update_style()

    def setMidiAwaitingCC(self, awaiting):
        """Set whether we're waiting for a CC assignment."""
        self._midi_awaiting_cc = awaiting
        self._update_style()

    def setMidiMapped(self, mapped):
        """Set whether this checkbox has a MIDI mapping."""
        self._midi_mapped = mapped
        self._update_style()

    def setMidiValue(self, midi_value):
        """Set the checkbox state from MIDI CC value (0-127).
        Respects enabled state - MIDI is ignored when widget is disabled.
        """
        # Don't apply MIDI if widget is disabled
        if not self.isEnabled():
            return

        # CC > 64 = ON, <= 64 = OFF (inverted if _global_invert is True)
        new_state = midi_value > 64
        if self._global_invert:
            new_state = not new_state
        # Only change if different to avoid signal loops
        if self.isChecked() != new_state:
            self._from_midi = True
            self.setChecked(new_state)
            self._from_midi = False

    def mousePressEvent(self, event):
        """Handle clicks for MIDI learn mode."""
        from PyQt6.QtCore import Qt

        if self._midi_learn_mode and self._midi_param_id:
            if event.button() == Qt.MouseButton.LeftButton:
                # Request MIDI mapping
                self.midiMappingRequested.emit(self._midi_param_id)
                event.accept()
                return
            elif event.button() == Qt.MouseButton.RightButton:
                # Clear MIDI mapping
                self.midiMappingCleared.emit(self._midi_param_id)
                event.accept()
                return

        # Normal checkbox behavior
        super().mousePressEvent(event)

    def _update_style(self):
        """Update visual style based on MIDI state."""
        if self._midi_awaiting_cc:
            # Pulsing border when waiting for CC
            self.setStyleSheet("""
                QCheckBox {
                    border: 2px solid #4a9fff;
                    border-radius: 3px;
                    padding: 2px 4px;
                    background-color: rgba(74, 159, 255, 0.15);
                }
            """)
        elif self._midi_learn_mode:
            # Dashed border when in learn mode
            self.setStyleSheet("""
                QCheckBox {
                    border: 1px dashed #666;
                    border-radius: 3px;
                    padding: 2px 4px;
                }
            """)
        elif self._midi_mapped:
            # Mapped: blue bold label text (no border/padding, keeps alignment)
            self.setStyleSheet("QCheckBox { color: #5a9bd8; font-weight: bold; }")
        else:
            # Reset to normal
            self.setStyleSheet("")


def setup_midi_checkbox(checkbox, param_id):
    """
    Add MIDI support to an existing QCheckBox.
    Returns the same checkbox with MIDI methods added.

    This is an alternative to using MidiCheckBox - it monkey-patches
    an existing QCheckBox with the required MIDI methods.
    """
    checkbox._midi_param_id = param_id
    checkbox._midi_learn_mode = False
    checkbox._midi_awaiting_cc = False
    checkbox._midi_mapped = False

    def setMidiParamId(self, param_id):
        self._midi_param_id = param_id
    checkbox.setMidiParamId = lambda p: setMidiParamId(checkbox, p)

    def setMidiLearnMode(self, active):
        self._midi_learn_mode = active
    checkbox.setMidiLearnMode = lambda a: setMidiLearnMode(checkbox, a)

    def setMidiAwaitingCC(self, awaiting):
        self._midi_awaiting_cc = awaiting
    checkbox.setMidiAwaitingCC = lambda a: setMidiAwaitingCC(checkbox, a)

    def setMidiMapped(self, mapped):
        self._midi_mapped = mapped
    checkbox.setMidiMapped = lambda m: setMidiMapped(checkbox, m)

    def setMidiValue(value):
        # Don't apply MIDI if widget is disabled
        if not checkbox.isEnabled():
            return
        # CC > 64 = ON, <= 64 = OFF (respects global invert)
        new_state = value > 64
        if MidiCheckBox._global_invert:
            new_state = not new_state
        checkbox.setChecked(new_state)
    checkbox.setMidiValue = setMidiValue

    return checkbox


class MidiButton(QPushButton):
    """
    A button with MIDI learn support.
    CC value > 64 triggers the button click.
    """

    midiMappingRequested = pyqtSignal(str)
    midiMappingCleared = pyqtSignal(str)

    def __init__(self, text="", parent=None):
        super().__init__(text, parent)

        self._midi_param_id = None
        self._midi_learn_mode = False
        self._midi_awaiting_cc = False
        self._midi_mapped = False
        self._last_midi_value = 0

    def setMidiParamId(self, param_id):
        self._midi_param_id = param_id

    def setMidiLearnMode(self, active):
        self._midi_learn_mode = active
        self._update_style()

    def setMidiAwaitingCC(self, awaiting):
        self._midi_awaiting_cc = awaiting
        self._update_style()

    def setMidiMapped(self, mapped):
        self._midi_mapped = mapped
        self._update_style()

    def setMidiValue(self, midi_value):
        """Trigger button on rising edge (CC goes > 64).
        Respects enabled state - MIDI is ignored when widget is disabled.
        """
        # Don't apply MIDI if widget is disabled
        if not self.isEnabled():
            self._last_midi_value = midi_value  # Still track for edge detection
            return

        # Trigger on rising edge only
        if midi_value > 64 and self._last_midi_value <= 64:
            self.click()
        self._last_midi_value = midi_value

    def mousePressEvent(self, event):
        if self._midi_learn_mode and self._midi_param_id:
            if event.button() == Qt.MouseButton.LeftButton:
                self.midiMappingRequested.emit(self._midi_param_id)
                event.accept()
                return
            elif event.button() == Qt.MouseButton.RightButton:
                self.midiMappingCleared.emit(self._midi_param_id)
                event.accept()
                return

        super().mousePressEvent(event)

    def _update_style(self):
        """Update visual style based on MIDI state."""
        if self._midi_awaiting_cc:
            self.setStyleSheet("""
                QPushButton {
                    border: 2px solid #4a9fff;
                    border-radius: 3px;
                    background-color: rgba(74, 159, 255, 0.15);
                }
            """)
        elif self._midi_learn_mode:
            self.setStyleSheet("""
                QPushButton {
                    border: 1px dashed #666;
                    border-radius: 3px;
                }
            """)
        elif self._midi_mapped:
            # Mapped: blue bold text (no border, keeps button sizing/alignment)
            self.setStyleSheet("QPushButton { color: #5a9bd8; font-weight: bold; }")
        else:
            self.setStyleSheet("")
