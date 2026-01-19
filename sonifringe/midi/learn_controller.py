"""
MIDI Learn Controller
Manages the MIDI learn mode state machine.
"""

from typing import Optional
from PyQt6.QtCore import QObject, pyqtSignal

from .mapping_manager import MidiMappingManager


class MidiLearnController(QObject):
    """
    Controls MIDI learn mode state machine.
    Coordinates between UI clicks and incoming MIDI CC messages.
    """

    # Signals
    learnModeChanged = pyqtSignal(bool)           # Global learn mode state
    waitingForCCChanged = pyqtSignal(str, bool)   # param_id, waiting
    mappingCreated = pyqtSignal(str, int, int)    # param_id, cc, channel
    mappingCleared = pyqtSignal(str)              # param_id

    def __init__(self, mapping_manager: MidiMappingManager):
        super().__init__()
        self._mapping_manager = mapping_manager
        self._learn_mode = False
        self._waiting_param: Optional[str] = None

    @property
    def learn_mode(self) -> bool:
        """Check if learn mode is active."""
        return self._learn_mode

    @property
    def waiting_param(self) -> Optional[str]:
        """Get the parameter currently waiting for CC, if any."""
        return self._waiting_param

    def set_learn_mode(self, active: bool):
        """Set learn mode on or off."""
        if self._learn_mode == active:
            return

        self._learn_mode = active

        # Clear waiting state when exiting learn mode
        if not active and self._waiting_param:
            self.waitingForCCChanged.emit(self._waiting_param, False)
            self._waiting_param = None

        self.learnModeChanged.emit(active)

    def toggle_learn_mode(self):
        """Toggle MIDI learn mode on/off."""
        self.set_learn_mode(not self._learn_mode)

    def select_parameter(self, param_id: str):
        """
        Select a parameter for MIDI learn.
        Called when user clicks on a widget in learn mode.
        """
        if not self._learn_mode:
            return

        # Deselect previous parameter if any
        if self._waiting_param:
            self.waitingForCCChanged.emit(self._waiting_param, False)

        # Select new parameter
        self._waiting_param = param_id
        self.waitingForCCChanged.emit(param_id, True)

    def cancel_selection(self):
        """Cancel the current parameter selection."""
        if self._waiting_param:
            self.waitingForCCChanged.emit(self._waiting_param, False)
            self._waiting_param = None

    def on_cc_received(self, cc: int, channel: int) -> bool:
        """
        Handle incoming CC during learn mode.
        Returns True if the CC was captured for learning (should not be processed normally).
        """
        if not self._learn_mode or not self._waiting_param:
            return False

        # Create the mapping
        self._mapping_manager.set_mapping(self._waiting_param, cc, channel)
        self.mappingCreated.emit(self._waiting_param, cc, channel)

        # Clear waiting state
        self.waitingForCCChanged.emit(self._waiting_param, False)
        self._waiting_param = None

        return True

    def clear_mapping(self, param_id: str):
        """
        Clear mapping for a parameter.
        Called when user right-clicks on a widget in learn mode.
        """
        self._mapping_manager.clear_mapping(param_id)
        self.mappingCleared.emit(param_id)

        # If this was the waiting param, clear that too
        if self._waiting_param == param_id:
            self.waitingForCCChanged.emit(param_id, False)
            self._waiting_param = None
