"""
MIDI Output Port
Sends MIDI CC feedback to hardware controllers for LED ring / motorized fader sync.
Thread-safe with deduplication and throttling.
"""

import time
from threading import Lock
from typing import Optional, Dict, Tuple, List

try:
    import mido
    MIDO_AVAILABLE = True
except ImportError:
    MIDO_AVAILABLE = False


class MidiOutputPort:
    """
    Non-blocking MIDI output for CC feedback.
    Deduplicates and throttles to avoid flooding the MIDI bus.
    """

    # Minimum interval between sends for the same CC (seconds)
    THROTTLE_INTERVAL = 0.010  # 10ms

    def __init__(self):
        self._port = None
        self._port_name: Optional[str] = None
        self._lock = Lock()

        # Deduplication: (channel, cc) -> last sent value
        self._last_values: Dict[Tuple[int, int], int] = {}

        # Throttling: (channel, cc) -> last send timestamp
        self._last_times: Dict[Tuple[int, int], float] = {}

    @staticmethod
    def is_available() -> bool:
        return MIDO_AVAILABLE

    @staticmethod
    def list_ports() -> List[str]:
        if not MIDO_AVAILABLE:
            return []
        try:
            return mido.get_output_names()
        except Exception as e:
            print(f"Error listing MIDI output ports: {e}")
            return []

    def open(self, port_name: str) -> bool:
        """Open a MIDI output port. Returns True on success."""
        if not MIDO_AVAILABLE:
            return False
        self.close()
        try:
            self._port = mido.open_output(port_name)
            self._port_name = port_name
            self._last_values.clear()
            self._last_times.clear()
            print(f"MIDI output opened: {port_name}")
            return True
        except Exception as e:
            print(f"Error opening MIDI output '{port_name}': {e}")
            self._port = None
            self._port_name = None
            return False

    def close(self):
        """Close the output port."""
        with self._lock:
            if self._port is not None:
                try:
                    self._port.close()
                except Exception:
                    pass
                self._port = None
                self._port_name = None

    def is_open(self) -> bool:
        return self._port is not None

    def is_echo(self, cc: int, value: int, channel: int = 0) -> bool:
        """Check if an incoming CC value matches what we recently sent (i.e. controller echo)."""
        key = (channel, cc)
        with self._lock:
            if key not in self._last_values:
                return False
            if self._last_values[key] != value:
                return False
            # Only treat as echo if sent recently (within 200ms)
            now = time.monotonic()
            last_time = self._last_times.get(key, 0.0)
            return (now - last_time) < 0.200

    def send_cc(self, cc: int, value: int, channel: int = 0):
        """
        Send a CC message with deduplication and throttling.
        value: 0-127
        """
        key = (channel, cc)
        value = max(0, min(127, int(value)))

        with self._lock:
            if self._port is None:
                return

            # Dedup: skip if same value already sent
            if self._last_values.get(key) == value:
                return

            # Throttle: skip if sent too recently
            now = time.monotonic()
            last_time = self._last_times.get(key, 0.0)
            if now - last_time < self.THROTTLE_INTERVAL:
                return

            try:
                msg = mido.Message('control_change',
                                   channel=channel, control=cc, value=value)
                self._port.send(msg)
                self._last_values[key] = value
                self._last_times[key] = now
            except Exception as e:
                print(f"MIDI output error: {e}")
