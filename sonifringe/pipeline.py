"""
Frame pipeline and analysis worker thread.

Phase 2a moves the per-frame analysis path off the Qt UI thread:

    AnalysisWorker (thread)                    UI thread (QTimer)
    -----------------------                    ------------------
    newest camera frame (latest-wins)          reads FeatureBus snapshot
      -> FramePipeline.process()                 -> FFT display, labels,
           source select / blend                    overlay, terminal
           line extraction (smoothed pos)        reads get_display()
           analyzer list -> merged features        -> pattern display,
           publish to FeatureBus                      line profile display

`FramePipeline` knows nothing about Qt. One analysis feeds two consumers:
the audio callback and the UI both read the same FeatureBus, so the UI
renders exactly the values the audio hears.

Threading conventions (matching the rest of the codebase):

- Scalar configuration (``source_blend``, ``line_pos_target``, generator
  slider parameters, ``target_fps``) is written by the UI thread as plain
  attribute writes and read by the worker. Single float/bool/str writes are
  atomic under CPython; worst case the worker sees a value one frame late.
- Structural mutations of analyzer internals (FFT size, window type -
  anything that swaps arrays) MUST go through ``configure(fn)``, which runs
  the mutation under the same lock the worker holds while analyzing.
- Array handoff to the UI goes through ``get_display()``: the worker stores
  freshly-created arrays each frame and never mutates them after storing,
  so the UI may read them without copying.
- Features go to the FeatureBus, which deep-copies arrays at publish time.
"""

import threading
import time

import cv2
import numpy as np


# Matches the old UI-timer smoothing feel: factor 0.15 per 16 ms frame
# (~100 ms glide). Expressed as a time constant so the glide speed no longer
# depends on the loop rate.
LINE_POS_SMOOTH_TAU = 0.102  # seconds


class FramePipeline:
    """The per-frame analysis path: source selection -> blend -> line
    extraction -> analyzers -> FeatureBus publish.

    Owns the analyzer list. Qt-free; safe to drive from any thread (one at
    a time). See module docstring for the cross-thread conventions.
    """

    def __init__(self, generator, camera, analyzers, feature_bus):
        self.generator = generator
        self.camera = camera  # may be None (headless tests)
        self.analyzers = list(analyzers)
        self.feature_bus = feature_bus

        # UI-configured scalars (plain writes from the UI thread)
        self.source_blend = 0.0   # 0 = simulator, 1 = camera
        self.line_pos_target = 0.5

        # Worker-side state
        self._line_pos_current = 0.5
        self._last_process_time = None  # monotonic, for dt + fps
        self._seq = 0
        self._fps_smoothed = 0.0
        self._ms_smoothed = 0.0

        # Held while analyzers run; configure() takes it for structural
        # mutations (e.g. FFT size change swaps the window array).
        self._config_lock = threading.Lock()

        # Latest processed frame/line for the UI (see get_display()).
        self._display_lock = threading.Lock()
        self._display = None

    def configure(self, fn):
        """Run a structural mutation (analyzer internals) safely.

        Blocks until the worker is between analyses; process() holds the
        same lock while running the analyzers (~1 ms), so UI stalls are
        negligible.
        """
        with self._config_lock:
            fn()

    def process(self, cam_frame=None):
        """Run one frame through the pipeline and publish features.

        Args:
            cam_frame: newest camera frame (already corrected), or None to
                use the simulator only. The caller (worker) fetches
                latest-wins; stale frames are dropped, never queued.

        Returns the merged feature dict (also published to the bus).
        """
        t_start = time.monotonic()
        dt = (t_start - self._last_process_time) if self._last_process_time else 1 / 60.0

        # --- Source selection / blend (same logic previously in app.py) ---
        sim_pattern = None
        if self.source_blend >= 1.0 and cam_frame is not None:
            pattern = cam_frame
        else:
            sim_pattern = self.generator.generate()
            if cam_frame is not None and self.source_blend > 0:
                if cam_frame.shape != sim_pattern.shape:
                    cam_frame = cv2.resize(cam_frame,
                                           (sim_pattern.shape[1], sim_pattern.shape[0]),
                                           interpolation=cv2.INTER_LINEAR)
                blend = self.source_blend
                pattern = (sim_pattern.astype(float) * (1 - blend) +
                           cam_frame.astype(float) * blend).astype(np.uint8)
            else:
                pattern = sim_pattern

        # --- Line extraction with time-based position smoothing ---
        coef = 1.0 - np.exp(-dt / LINE_POS_SMOOTH_TAU)
        self._line_pos_current += (self.line_pos_target - self._line_pos_current) * coef
        line_pos = self._line_pos_current
        line = self.generator.get_line(pattern, line_pos)

        # Pre-tonal contrast line: measured from the un-stretched camera
        # signal so contrast reflects true optical fringe visibility.
        contrast_line = None
        if cam_frame is not None and self.source_blend > 0 and self.camera is not None:
            cam_raw = self.camera.get_frame_pretonal()
            if cam_raw is not None:
                if cam_raw.shape != pattern.shape:
                    cam_raw = cv2.resize(cam_raw, (pattern.shape[1], pattern.shape[0]),
                                         interpolation=cv2.INTER_LINEAR)
                cam_raw_line = self.generator.get_line(cam_raw, line_pos)
                if self.source_blend >= 1.0 or sim_pattern is None:
                    contrast_line = cam_raw_line
                else:
                    sim_line = self.generator.get_line(sim_pattern, line_pos)
                    b = self.source_blend
                    contrast_line = (sim_line.astype(float) * (1 - b) +
                                     cam_raw_line.astype(float) * b)

        # --- Run analyzer list (locked against structural config changes) ---
        context = {'contrast_line': contrast_line}
        features = {}
        with self._config_lock:
            for analyzer in self.analyzers:
                features.update(analyzer.analyze(pattern, line, context))

        # --- Staleness / perf metadata ---
        t_end = time.monotonic()
        self._seq += 1
        if self._last_process_time is not None and dt > 0:
            self._fps_smoothed += (1.0 / dt - self._fps_smoothed) * 0.1
        self._ms_smoothed += ((t_end - t_start) * 1000.0 - self._ms_smoothed) * 0.1
        self._last_process_time = t_start
        features['meta.seq'] = self._seq
        features['meta.time'] = t_end
        features['meta.pipeline_fps'] = self._fps_smoothed
        features['meta.pipeline_ms'] = self._ms_smoothed

        self.feature_bus.publish(features)

        # --- Display handoff (arrays are fresh this frame, never mutated) ---
        with self._display_lock:
            self._display = {
                'pattern': pattern,
                'line': line,
                'line_pos': line_pos,
                'cam_active': cam_frame is not None,
                'seq': self._seq,
            }

        return features

    def get_display(self):
        """Latest processed frame/line for UI rendering (or None at startup).

        Returns {'pattern', 'line', 'line_pos', 'cam_active', 'seq'}. The
        arrays are safe to read without copying (worker never mutates them
        after handoff).
        """
        with self._display_lock:
            return self._display


class AnalysisWorker(threading.Thread):
    """Daemon thread driving the FramePipeline at a target rate.

    Each iteration fetches the *newest* camera frame (latest-wins - the
    camera capture thread overwrites its buffer, so stale frames are
    dropped, never queued) and runs one pipeline pass. Camera frames may be
    analyzed more than once when the loop outpaces the camera; this matches
    the old 60 Hz QTimer behavior that the analyzer smoothing and motion
    detection are tuned against.
    """

    def __init__(self, pipeline, target_fps=60.0):
        super().__init__(name="AnalysisWorker", daemon=True)
        self.pipeline = pipeline
        self.target_fps = float(target_fps)
        self._stop_event = threading.Event()

    def run(self):
        # Absolute-deadline pacing: sleep toward the next scheduled tick
        # rather than a fixed per-iteration delay, so timer slop doesn't
        # accumulate and the average rate holds at target_fps.
        next_tick = time.monotonic()
        while not self._stop_event.is_set():
            period = 1.0 / self.target_fps if self.target_fps > 0 else 0.016
            next_tick += period
            camera = self.pipeline.camera
            cam_frame = None
            if camera is not None and camera.is_running():
                cam_frame = camera.get_frame()  # newest frame or None
            try:
                self.pipeline.process(cam_frame)
            except Exception as e:
                # Never let one bad frame kill the analysis stream mid-set.
                print(f"AnalysisWorker: frame skipped ({e!r})")
            remaining = next_tick - time.monotonic()
            if remaining > 0:
                self._stop_event.wait(remaining)
            else:
                next_tick = time.monotonic()  # fell behind; don't burst-catch-up

    def stop(self, timeout=2.0):
        """Signal the worker to exit and wait for it."""
        self._stop_event.set()
        if self.is_alive():
            self.join(timeout=timeout)
