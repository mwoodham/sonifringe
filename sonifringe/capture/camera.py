"""
Camera Capture Module
Threaded capture from USB/UVC devices with image corrections.
"""

import cv2
import numpy as np
from threading import Thread, Lock
from typing import Optional, List, Tuple, Dict
import time
import platform
import subprocess


class CameraCapture:
    """
    Threaded camera capture with image corrections.
    Captures frames in background thread, provides latest frame on demand.
    """

    def __init__(self, device_id: int = 0):
        self.device_id = device_id
        self.cap: Optional[cv2.VideoCapture] = None
        self.running = False
        self._thread: Optional[Thread] = None

        # Frame buffer (latest frame only)
        self._frame: Optional[np.ndarray] = None
        self._frame_lock = Lock()
        self._frame_count = 0
        self._fps = 0.0

        # Image corrections
        self.brightness = 0  # -100 to 100
        self.contrast = 1.0  # 0.5 to 2.0
        self.flip_h = False
        self.flip_v = False
        self.auto_contrast = False

        # Region of interest (normalized 0-1)
        self.roi_x = 0.0  # offset from center
        self.roi_y = 0.0
        self.roi_zoom = 1.0  # 1.0 = full frame, 2.0 = 2x zoom

        # Resolution (None = keep native aspect ratio)
        self.target_width = None
        self.target_height = None

        # Status
        self.status = "Stopped"
        self.last_error = ""

    @staticmethod
    def _get_macos_camera_names() -> Dict[int, str]:
        """
        Get camera names on macOS using AVFoundation via PyObjC.
        This returns names in the same order as OpenCV's CAP_AVFOUNDATION backend.
        Falls back to generic names if PyObjC is unavailable.
        """
        names = {}
        if platform.system() != 'Darwin':
            return names

        try:
            # PyObjC gives us direct access to AVFoundation device enumeration
            # which matches OpenCV's CAP_AVFOUNDATION device ordering
            from AVFoundation import AVCaptureDevice, AVMediaTypeVideo
            devices = AVCaptureDevice.devicesWithMediaType_(AVMediaTypeVideo)
            for idx, device in enumerate(devices):
                names[idx] = device.localizedName()
        except ImportError:
            # PyObjC not available - fall back to generic names
            # (system_profiler order doesn't match OpenCV indices reliably)
            pass
        except Exception:
            pass

        return names

    @staticmethod
    def list_devices(max_devices: int = 8) -> List[Tuple[int, str]]:
        """
        List available capture devices.
        Returns list of (device_id, description) tuples.
        """
        import os
        import sys

        # Suppress OpenCV warnings during device scanning
        stderr_fd = sys.stderr.fileno() if hasattr(sys.stderr, 'fileno') else None
        devnull_fd = None
        saved_stderr_fd = None

        if stderr_fd is not None:
            try:
                devnull_fd = os.open(os.devnull, os.O_WRONLY)
                saved_stderr_fd = os.dup(stderr_fd)
            except (OSError, AttributeError):
                devnull_fd = None
                saved_stderr_fd = None

        devices = []
        # Use appropriate backend for macOS
        backend = cv2.CAP_AVFOUNDATION if platform.system() == 'Darwin' else cv2.CAP_ANY

        # Get device names on macOS
        camera_names = CameraCapture._get_macos_camera_names()

        for i in range(max_devices):
            try:
                # Suppress stderr at OS level (catches OpenCV C++ warnings)
                if devnull_fd is not None and saved_stderr_fd is not None:
                    os.dup2(devnull_fd, stderr_fd)

                cap = cv2.VideoCapture(i, backend)
                if cap.isOpened():
                    # Try to read a test frame to verify it actually works
                    ret, test_frame = cap.read()
                    if ret and test_frame is not None and test_frame.size > 0:
                        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
                        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
                        # Use device name if available
                        name = camera_names.get(i, f"Device {i}")
                        desc = f"{name} ({width}x{height})"
                        devices.append((i, desc))
                    cap.release()
            except Exception:
                pass
            finally:
                # Restore stderr
                if devnull_fd is not None and saved_stderr_fd is not None:
                    os.dup2(saved_stderr_fd, stderr_fd)

        # Clean up file descriptors
        if devnull_fd is not None:
            os.close(devnull_fd)
        if saved_stderr_fd is not None:
            os.close(saved_stderr_fd)

        return devices

    def start(self, device_id: Optional[int] = None) -> bool:
        """Start capturing from the specified device."""
        if self.running:
            self.stop()

        if device_id is not None:
            self.device_id = device_id

        try:
            # Use appropriate backend for macOS (AVFoundation)
            backend = cv2.CAP_AVFOUNDATION if platform.system() == 'Darwin' else cv2.CAP_ANY
            self.cap = cv2.VideoCapture(self.device_id, backend)

            if not self.cap.isOpened():
                self.last_error = f"Could not open device {self.device_id}"
                self.status = "Error"
                return False

            # Try to set resolution (may not be supported)
            self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
            self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)

            # Warmup: read and discard a few frames (cameras need time to initialize)
            for _ in range(5):
                ret, frame = self.cap.read()
                if ret and frame is not None and frame.size > 0:
                    break
                time.sleep(0.1)

            # Verify we can actually read frames
            ret, test_frame = self.cap.read()
            if not ret or test_frame is None or test_frame.size == 0:
                self.last_error = f"Device {self.device_id} opened but cannot read frames (check camera permissions)"
                self.status = "Error"
                self.cap.release()
                self.cap = None
                return False

            self.running = True
            self.status = "Running"
            self._frame_count = 0

            # Start capture thread
            self._thread = Thread(target=self._capture_loop, daemon=True)
            self._thread.start()

            return True

        except Exception as e:
            self.last_error = str(e)
            self.status = "Error"
            return False

    def stop(self):
        """Stop capturing."""
        self.running = False
        if self._thread:
            self._thread.join(timeout=1.0)
            if self._thread.is_alive():
                print("Warning: Camera capture thread did not terminate in time")
            self._thread = None
        if self.cap:
            try:
                self.cap.release()
            except Exception as e:
                print(f"Error releasing camera: {e}")
            self.cap = None
        self.status = "Stopped"
        with self._frame_lock:
            self._frame = None

    def _capture_loop(self):
        """Background capture loop."""
        last_time = time.time()
        frame_times = []
        failed_reads = 0
        max_failed_reads = 30  # Stop after too many failures

        while self.running:
            if self.cap is None:
                break

            ret, frame = self.cap.read()
            if not ret or frame is None or frame.size == 0:
                failed_reads += 1
                self.last_error = f"Failed to read frame ({failed_reads})"
                if failed_reads >= max_failed_reads:
                    self.status = "Error: Too many failed reads"
                    self.running = False
                    break
                time.sleep(0.01)
                continue

            # Check if frame is actually valid (not all zeros/black)
            if np.max(frame) == 0:
                failed_reads += 1
                self.last_error = "Receiving black frames (check permissions)"
                time.sleep(0.01)
                continue

            failed_reads = 0  # Reset on successful read

            # Convert to grayscale
            if len(frame.shape) == 3:
                frame = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

            # Store frame
            with self._frame_lock:
                self._frame = frame
                self._frame_count += 1

            # Calculate FPS
            now = time.time()
            frame_times.append(now - last_time)
            last_time = now
            if len(frame_times) > 30:
                frame_times.pop(0)
            if frame_times:
                self._fps = 1.0 / (sum(frame_times) / len(frame_times))

    def get_frame(self) -> Optional[np.ndarray]:
        """
        Get the latest captured frame with corrections applied.
        Returns None if no frame available.
        """
        with self._frame_lock:
            if self._frame is None:
                return None
            frame = self._frame.copy()

        # Validate frame before processing
        if frame is None or frame.size == 0:
            return None

        # Apply corrections
        frame = self._apply_corrections(frame)

        return frame

    def get_frame_raw(self) -> Optional[np.ndarray]:
        """Get the raw frame without corrections."""
        with self._frame_lock:
            if self._frame is None:
                return None
            return self._frame.copy()

    def _apply_corrections(self, frame: np.ndarray) -> np.ndarray:
        """Apply all image corrections to a frame."""

        # Apply ROI / zoom
        frame = self._apply_roi(frame)

        # Flip if needed
        if self.flip_h:
            frame = cv2.flip(frame, 1)
        if self.flip_v:
            frame = cv2.flip(frame, 0)

        # Auto-contrast (histogram normalization)
        if self.auto_contrast:
            frame = cv2.equalizeHist(frame)

        # Brightness and contrast
        # new_pixel = contrast * pixel + brightness
        if self.brightness != 0 or self.contrast != 1.0:
            frame = frame.astype(np.float32)
            frame = self.contrast * frame + self.brightness
            frame = np.clip(frame, 0, 255).astype(np.uint8)

        # Resize to target resolution if specified
        if self.target_width is not None and self.target_height is not None:
            if frame.shape[0] != self.target_height or frame.shape[1] != self.target_width:
                frame = cv2.resize(frame, (self.target_width, self.target_height),
                                 interpolation=cv2.INTER_LINEAR)

        return frame

    def _apply_roi(self, frame: np.ndarray) -> np.ndarray:
        """Apply region of interest (crop and zoom)."""
        h, w = frame.shape[:2]

        # Calculate crop region based on zoom
        if self.roi_zoom <= 1.0:
            return frame

        # Size of cropped region
        crop_w = int(w / self.roi_zoom)
        crop_h = int(h / self.roi_zoom)

        # Center point with offset
        cx = w // 2 + int(self.roi_x * w / 2)
        cy = h // 2 + int(self.roi_y * h / 2)

        # Crop boundaries
        x1 = max(0, cx - crop_w // 2)
        y1 = max(0, cy - crop_h // 2)
        x2 = min(w, x1 + crop_w)
        y2 = min(h, y1 + crop_h)

        # Adjust if hitting edges
        if x2 - x1 < crop_w:
            x1 = max(0, x2 - crop_w)
        if y2 - y1 < crop_h:
            y1 = max(0, y2 - crop_h)

        return frame[y1:y2, x1:x2]

    def set_brightness(self, value: float):
        """Set brightness adjustment (-100 to 100)."""
        self.brightness = np.clip(value, -100, 100)

    def set_contrast(self, value: float):
        """Set contrast adjustment (0.5 to 2.0)."""
        self.contrast = np.clip(value, 0.5, 2.0)

    def set_roi(self, x: float, y: float, zoom: float):
        """Set region of interest (x, y offset -1 to 1, zoom 1.0+)."""
        self.roi_x = np.clip(x, -1, 1)
        self.roi_y = np.clip(y, -1, 1)
        self.roi_zoom = max(1.0, zoom)

    def set_flip(self, horizontal: bool, vertical: bool):
        """Set flip options."""
        self.flip_h = horizontal
        self.flip_v = vertical

    def set_auto_contrast(self, enabled: bool):
        """Enable/disable auto-contrast (histogram equalization)."""
        self.auto_contrast = enabled

    def set_exposure(self, value: float):
        """
        Set camera exposure (if supported).
        Value range depends on camera.
        """
        if self.cap:
            self.cap.set(cv2.CAP_PROP_EXPOSURE, value)

    def is_running(self) -> bool:
        """Check if capture is running."""
        return self.running

    def get_fps(self) -> float:
        """Get current capture FPS."""
        return self._fps

    def get_frame_count(self) -> int:
        """Get total frames captured."""
        return self._frame_count

    def get_status(self) -> str:
        """Get current status string."""
        if self.running:
            if self._frame_count > 0:
                return f"Running ({self._fps:.1f} fps, {self._frame_count} frames)"
            else:
                return f"Starting... ({self.last_error})" if self.last_error else "Starting..."
        if self.last_error and self.status == "Error":
            return f"Error: {self.last_error}"
        return self.status
