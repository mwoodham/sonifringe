"""
MIDI Input Thread
Background thread for receiving MIDI messages.
Follows the CameraCapture pattern for thread-safe operation.
"""

import queue
from threading import Thread, Lock
from typing import Optional, List, Dict

try:
    import mido
    MIDO_AVAILABLE = True
except ImportError:
    MIDO_AVAILABLE = False


class MidiInputThread:
    """
    Background thread for MIDI input.
    Reads CC messages and queues them for processing on the main thread.
    """

    def __init__(self):
        self.running = False
        self._thread: Optional[Thread] = None
        self._port = None
        self._port_name: Optional[str] = None
        self._lock = Lock()

        # Thread-safe queue for CC messages
        self._message_queue: queue.Queue = queue.Queue(maxsize=256)

        # Status tracking
        self.status = "Stopped"
        self.last_error = ""

    @staticmethod
    def is_available() -> bool:
        """Check if MIDI support is available."""
        return MIDO_AVAILABLE

    @staticmethod
    def list_ports() -> List[str]:
        """List available MIDI input ports."""
        if not MIDO_AVAILABLE:
            return []
        try:
            return mido.get_input_names()
        except Exception as e:
            print(f"Error listing MIDI ports: {e}")
            return []

    @property
    def port_name(self) -> Optional[str]:
        """Get the current port name."""
        return self._port_name

    def start(self, port_name: Optional[str] = None) -> bool:
        """
        Start listening on the specified port.
        If port_name is None, tries to open the first available port.
        Returns True if successful.
        """
        if not MIDO_AVAILABLE:
            self.last_error = "mido library not installed"
            self.status = "Error: mido not available"
            return False

        if self.running:
            self.stop()

        # Find port to use
        ports = self.list_ports()
        if not ports:
            self.last_error = "No MIDI input ports available"
            self.status = "No MIDI devices"
            return False

        if port_name is None:
            port_name = ports[0]
        elif port_name not in ports:
            self.last_error = f"Port '{port_name}' not found"
            self.status = "Port not found"
            return False

        try:
            self._port = mido.open_input(port_name)
            self._port_name = port_name
            self.running = True
            self.status = f"Connected: {port_name}"
            self.last_error = ""

            # Start background thread
            self._thread = Thread(target=self._input_loop, daemon=True)
            self._thread.start()

            return True

        except Exception as e:
            self.last_error = str(e)
            self.status = f"Error: {e}"
            self._port = None
            self._port_name = None
            return False

    def stop(self):
        """Stop listening and close the port."""
        self.running = False

        if self._thread is not None:
            self._thread.join(timeout=1.0)
            self._thread = None

        if self._port is not None:
            try:
                self._port.close()
            except Exception:
                pass
            self._port = None

        self._port_name = None
        self.status = "Stopped"

        # Clear the queue
        while not self._message_queue.empty():
            try:
                self._message_queue.get_nowait()
            except queue.Empty:
                break

    def _input_loop(self):
        """Background loop - reads MIDI, filters CC, enqueues."""
        while self.running:
            if self._port is None:
                break

            try:
                # Use iter_pending() for non-blocking read
                for msg in self._port.iter_pending():
                    if msg.type == 'control_change':
                        # Build message once to avoid reconstruction
                        midi_msg = {
                            'cc': msg.control,
                            'value': msg.value,
                            'channel': msg.channel
                        }
                        try:
                            self._message_queue.put_nowait(midi_msg)
                        except queue.Full:
                            # Drop oldest if queue full (prevents backup)
                            try:
                                self._message_queue.get_nowait()
                                self._message_queue.put_nowait(midi_msg)
                            except (queue.Empty, queue.Full):
                                # Silently drop if still problematic
                                pass

            except Exception as e:
                if self.running:
                    self.last_error = str(e)
                    self.status = f"Disconnected: {e}"
                    print(f"MIDI input error (device disconnected?): {e}")
                    # Mark as not running so is_connected() returns False
                    self.running = False
                break

            # Small sleep to prevent CPU spinning
            import time
            time.sleep(0.001)

        # Thread exiting - ensure state reflects this
        if self.running:
            # Loop exited unexpectedly (port became None)
            self.running = False
            self.status = "Disconnected"
            print("MIDI input thread exited unexpectedly")

    def get_messages(self) -> List[Dict]:
        """
        Get all pending CC messages (called from main thread).
        Returns list of dicts with 'cc', 'value', 'channel' keys.
        """
        messages = []
        while not self._message_queue.empty():
            try:
                messages.append(self._message_queue.get_nowait())
            except queue.Empty:
                break
        return messages

    def is_connected(self) -> bool:
        """Check if currently connected to a MIDI port."""
        return self.running and self._port is not None
