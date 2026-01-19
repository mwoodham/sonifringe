"""
MIDI-enabled Checkbox
Adds MIDI learn support to checkboxes for toggle control.
"""

from PyQt6.QtWidgets import QCheckBox
from PyQt6.QtCore import pyqtSignal


class MidiCheckBox(QCheckBox):
    """
    A checkbox with MIDI learn support.
    CC value > 64 = ON, <= 64 = OFF.
    """

    # Signals for MIDI learn
    midiMappingRequested = pyqtSignal(str)  # Emitted when clicked in learn mode
    midiMappingCleared = pyqtSignal(str)    # Emitted on right-click in learn mode

    def __init__(self, text="", parent=None):
        super().__init__(text, parent)

        # MIDI state
        self._midi_param_id = None
        self._midi_learn_mode = False
        self._midi_awaiting_cc = False
        self._midi_mapped = False

        # Store original stylesheet
        self._original_style = ""

    def setMidiParamId(self, param_id):
        """Set the parameter ID for MIDI mapping."""
        self._midi_param_id = param_id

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
        """Set the checkbox state from MIDI CC value (0-127)."""
        # CC > 64 = ON, <= 64 = OFF
        new_state = midi_value > 64
        # Only change if different to avoid signal loops
        if self.isChecked() != new_state:
            self.setChecked(new_state)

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
            # Indicator when mapped
            self.setStyleSheet("""
                QCheckBox {
                    border-left: 3px solid #6a8aaa;
                    padding-left: 4px;
                }
            """)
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
        # CC > 64 = ON, <= 64 = OFF
        checkbox.setChecked(value > 64)
    checkbox.setMidiValue = setMidiValue

    return checkbox
