"""
MIDI Mapping Manager
Handles persistence and application of MIDI CC mappings.
Follows the PresetManager pattern for file I/O.
"""

import json
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any
from PyQt6.QtWidgets import QWidget


class MidiMappingManager:
    """
    Manages MIDI CC to parameter mappings.
    Persists mappings to JSON and applies incoming CC values to widgets.
    """

    MAPPING_FILE = "midi_mappings.json"

    def __init__(self, app_dir: Optional[str] = None):
        # Storage path (follows PresetManager pattern)
        if app_dir:
            self.storage_dir = Path(app_dir)
        else:
            self.storage_dir = Path.home() / ".sonifringe"
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        self.mapping_path = self.storage_dir / self.MAPPING_FILE

        # Mappings: parameter_id -> {cc, channel}
        self.mappings: Dict[str, Dict[str, int]] = {}

        # Reverse lookup: (channel, cc) -> [parameter_ids] (for fan-out)
        self._cc_to_params: Dict[Tuple[int, int], List[str]] = {}

        # Registered widgets: parameter_id -> widget
        self._widgets: Dict[str, QWidget] = {}

        # Last used port (for auto-reconnect)
        self.last_port: Optional[str] = None

        # Output port for CC feedback (set externally)
        self._output_port = None

        # Load existing mappings
        self._load_mappings()

    def _load_mappings(self):
        """Load mappings from JSON file."""
        if not self.mapping_path.exists():
            return

        try:
            with open(self.mapping_path, 'r') as f:
                data = json.load(f)

            self.mappings = data.get('mappings', {})
            self.last_port = data.get('last_port')

            # Rebuild reverse lookup
            self._rebuild_reverse_lookup()

        except (json.JSONDecodeError, IOError) as e:
            print(f"Warning: Could not load MIDI mappings: {e}")
            self.mappings = {}

    def _save_mappings(self):
        """Save mappings to JSON file."""
        try:
            data = {
                'version': 1,
                'mappings': self.mappings,
                'last_port': self.last_port
            }
            with open(self.mapping_path, 'w') as f:
                json.dump(data, f, indent=2)
        except IOError as e:
            print(f"Warning: Could not save MIDI mappings: {e}")

    def _rebuild_reverse_lookup(self):
        """Rebuild the CC -> params reverse lookup from mappings."""
        self._cc_to_params = {}
        for param_id, mapping in self.mappings.items():
            key = (mapping['channel'], mapping['cc'])
            if key not in self._cc_to_params:
                self._cc_to_params[key] = []
            self._cc_to_params[key].append(param_id)

    def register_widget(self, param_id: str, widget: QWidget):
        """
        Register a widget for MIDI control.
        The widget should have setMidiValue(int) and setMidiMapped(bool) methods.
        """
        self._widgets[param_id] = widget

        # If this param already has a mapping, mark the widget as mapped
        if param_id in self.mappings:
            if hasattr(widget, 'setMidiMapped'):
                widget.setMidiMapped(True)

    def unregister_widget(self, param_id: str):
        """Unregister a widget."""
        if param_id in self._widgets:
            del self._widgets[param_id]

    def set_mapping(self, param_id: str, cc: int, channel: int = 0):
        """
        Set or update a mapping for a parameter.
        Replaces any existing mapping for this parameter.
        One CC can map to multiple parameters (fan-out).
        """
        # Remove from old CC lookup if this param already has a mapping
        if param_id in self.mappings:
            old = self.mappings[param_id]
            old_key = (old['channel'], old['cc'])
            if old_key in self._cc_to_params:
                if param_id in self._cc_to_params[old_key]:
                    self._cc_to_params[old_key].remove(param_id)
                # Clean up empty lists
                if not self._cc_to_params[old_key]:
                    del self._cc_to_params[old_key]

        # Add new mapping
        self.mappings[param_id] = {'cc': cc, 'channel': channel}

        # Update reverse lookup
        key = (channel, cc)
        if key not in self._cc_to_params:
            self._cc_to_params[key] = []
        if param_id not in self._cc_to_params[key]:
            self._cc_to_params[key].append(param_id)

        # Mark widget as mapped
        if param_id in self._widgets:
            widget = self._widgets[param_id]
            if hasattr(widget, 'setMidiMapped'):
                widget.setMidiMapped(True)

        self._save_mappings()

    def clear_mapping(self, param_id: str):
        """Remove mapping for a parameter."""
        if param_id not in self.mappings:
            return

        # Remove from reverse lookup
        old = self.mappings[param_id]
        old_key = (old['channel'], old['cc'])
        if old_key in self._cc_to_params:
            if param_id in self._cc_to_params[old_key]:
                self._cc_to_params[old_key].remove(param_id)
            if not self._cc_to_params[old_key]:
                del self._cc_to_params[old_key]

        # Remove mapping
        del self.mappings[param_id]

        # Mark widget as unmapped
        if param_id in self._widgets:
            widget = self._widgets[param_id]
            if hasattr(widget, 'setMidiMapped'):
                widget.setMidiMapped(False)

        self._save_mappings()

    def clear_all_mappings(self):
        """Clear all mappings."""
        # Mark all widgets as unmapped
        for param_id in self.mappings:
            if param_id in self._widgets:
                widget = self._widgets[param_id]
                if hasattr(widget, 'setMidiMapped'):
                    widget.setMidiMapped(False)

        self.mappings = {}
        self._cc_to_params = {}
        self._save_mappings()

    def get_mapping(self, param_id: str) -> Optional[Dict[str, int]]:
        """Get the mapping for a parameter, or None if not mapped."""
        return self.mappings.get(param_id)

    def get_params_for_cc(self, cc: int, channel: int = 0) -> List[str]:
        """Get all parameter IDs mapped to a CC."""
        return self._cc_to_params.get((channel, cc), [])

    def process_cc(self, cc: int, value: int, channel: int = 0) -> List[str]:
        """
        Process incoming CC and update mapped widgets.
        Returns list of affected parameter IDs.
        Ignores controller echoes of values we recently sent.
        """
        # Suppress echoes from controller reflecting our output
        if self._output_port is not None and self._output_port.is_echo(cc, value, channel):
            return []

        key = (channel, cc)
        if key not in self._cc_to_params:
            return []

        affected = []
        for param_id in self._cc_to_params[key]:
            if param_id in self._widgets:
                widget = self._widgets[param_id]
                if hasattr(widget, 'setMidiValue'):
                    widget.setMidiValue(value)
                    affected.append(param_id)

        return affected

    def set_last_port(self, port_name: Optional[str]):
        """Set the last used MIDI port (for auto-reconnect)."""
        self.last_port = port_name
        self._save_mappings()

    def get_mapping_count(self) -> int:
        """Get the number of active mappings."""
        return len(self.mappings)

    def get_all_mappings(self) -> Dict[str, Dict[str, int]]:
        """Get a copy of all mappings."""
        return self.mappings.copy()

    # ─────────────────────────────────────────────────────────────────
    # MIDI Output Feedback
    # ─────────────────────────────────────────────────────────────────

    def set_output_port(self, output_port):
        """Set the MidiOutputPort instance for CC feedback."""
        self._output_port = output_port

    def send_feedback(self, param_id: str, normalized_value: float):
        """
        Send CC feedback for a parameter.
        normalized_value: 0.0 to 1.0
        """
        if self._output_port is None or not self._output_port.is_open():
            return
        mapping = self.mappings.get(param_id)
        if mapping is None:
            return
        midi_value = int(round(normalized_value * 127))
        self._output_port.send_cc(mapping['cc'], midi_value, mapping['channel'])

    def send_feedback_from_widget(self, param_id: str):
        """Read the widget's current value, normalize, and send feedback."""
        if param_id not in self._widgets or param_id not in self.mappings:
            return
        widget = self._widgets[param_id]
        if hasattr(widget, 'value') and hasattr(widget, 'min_val') and hasattr(widget, 'max_val'):
            val_range = widget.max_val - widget.min_val
            if val_range > 0:
                normalized = (widget.value() - widget.min_val) / val_range
                self.send_feedback(param_id, normalized)
        elif hasattr(widget, 'isChecked'):
            checked = widget.isChecked()
            # Respect global invert setting (matches MidiCheckBox input behavior)
            if hasattr(widget, '_global_invert') and widget._global_invert:
                checked = not checked
            self.send_feedback(param_id, 1.0 if checked else 0.0)

    def send_all_feedback(self):
        """Send feedback for all mapped parameters."""
        for param_id in self.mappings:
            self.send_feedback_from_widget(param_id)
