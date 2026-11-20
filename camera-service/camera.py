import logging
import os
import threading
import time
from typing import Optional

import cv2

from config import CameraConfig
from errors import (
    CameraAlreadyRunningError,
    CameraNotRunningError,
    CameraReadError,
    CameraServiceError,
    CameraUnavailableError,
)

logger = logging.getLogger(__name__)


class CameraManager:
    """Owns the webcam in a background thread and exposes the latest frame."""

    def __init__(self, config: CameraConfig) -> None:
        self.config = config
        self._condition = threading.Condition()
        self._stop_event = threading.Event()
        self._ready_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._state = 'stopped'
        self._running = False
        self._latest_frame = None
        self._latest_jpeg: Optional[bytes] = None
        self._frame_id = 0
        self._width = 0
        self._height = 0
        self._fps = 0.0
        self._last_error: Optional[str] = None
        self._start_error: Optional[Exception] = None
        self._session_id = 0

    @property
    def is_running(self) -> bool:
        with self._condition:
            return self._running

    @property
    def state(self) -> str:
        with self._condition:
            return self._state

    @property
    def latest_frame(self):
        with self._condition:
            return None if self._latest_frame is None else self._latest_frame.copy()

    @property
    def latest_jpeg(self) -> Optional[bytes]:
        with self._condition:
            return self._latest_jpeg

    @property
    def session_id(self) -> int:
        with self._condition:
            return self._session_id

    def start(self) -> dict:
        with self._condition:
            if self._state in ('starting', 'running'):
                raise CameraAlreadyRunningError('Camera is already running')

            self._state = 'starting'
            self._running = False
            self._last_error = None
            self._start_error = None
            self._session_id += 1
            self._frame_id = 0
            self._latest_frame = None
            self._latest_jpeg = None
            self._stop_event.clear()
            self._condition.notify_all()
            self._ready_event.clear()
            self._thread = threading.Thread(
                target=self._capture_loop,
                name='camera-capture',
                daemon=True,
            )

        self._thread.start()

        if not self._ready_event.wait(self.config.start_timeout):
            try:
                self.stop()
            except CameraServiceError:
                logger.debug('Camera was already stopped during start timeout')

            raise CameraUnavailableError(
                f'Timed out starting camera index {self.config.camera_index}'
            )

        with self._condition:
            error = self._start_error

        if error is not None:
            raise error

        return self.status()

    def stop(self) -> dict:
        with self._condition:
            if self._state in ('stopped', 'error'):
                raise CameraNotRunningError('Camera is not running')

            self._state = 'stopping'
            self._stop_event.set()
            self._session_id += 1
            self._condition.notify_all()
            thread = self._thread

        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout=self.config.stop_timeout)

        with self._condition:
            if thread is not None and thread.is_alive():
                self._last_error = 'Timed out while stopping the camera'
                self._state = 'error'
            else:
                self._state = 'stopped'
                self._last_error = None

            self._running = False
            self._latest_frame = None
            self._latest_jpeg = None
            self._condition.notify_all()

        return self.status()

    def status(self) -> dict:
        with self._condition:
            return {
                'state': self._state,
                'running': self._running,
                'camera_index': self.config.camera_index,
                'requested_resolution': {
                    'width': self.config.width or None,
                    'height': self.config.height or None,
                },
                'resolution': {
                    'width': self._width or None,
                    'height': self._height or None,
                },
                'fps': round(self._fps, 1) if self._fps else None,
                'frames_captured': self._frame_id,
                'last_error': self._last_error,
            }

    def wait_for_jpeg(
        self,
        after_id: int = 0,
        timeout: Optional[float] = None,
        session_id: Optional[int] = None,
    ) -> Optional[tuple[int, bytes]]:
        """Wait for a frame newer than `after_id`; returns None when stopped."""
        timeout = self.config.frame_timeout if timeout is None else timeout
        deadline = time.monotonic() + timeout

        with self._condition:
            while True:
                if session_id is not None and self._session_id != session_id:
                    return None

                if self._frame_id > after_id and self._latest_jpeg is not None:
                    return self._frame_id, self._latest_jpeg

                if self._state != 'running':
                    return None

                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    return None

                self._condition.wait(remaining)

    def _capture_loop(self) -> None:
        capture = None
        was_starting = False

        try:
            capture = self._open_capture()
            self._configure_capture(capture)
            frame = self._read_first_frame(capture)
            jpeg = self._encode_jpeg(frame)
            self._store_frame(frame, jpeg, capture)

            with self._condition:
                was_starting = self._state == 'starting'
                self._state = 'running'
                self._running = True
                self._last_error = None
                self._condition.notify_all()

            self._ready_event.set()
            logger.info(
                'Camera %s started at %sx%s',
                self.config.camera_index,
                self._width,
                self._height,
            )

            consecutive_failures = 0
            while not self._stop_event.is_set():
                ok, frame = capture.read()
                if not ok or frame is None or frame.size == 0:
                    consecutive_failures += 1
                    if consecutive_failures >= self.config.max_read_failures:
                        raise CameraReadError(
                            f'Failed to read {consecutive_failures} consecutive frames '
                            f'from camera index {self.config.camera_index}'
                        )
                    logger.warning('Frame read failed (%s/%s)', consecutive_failures, self.config.max_read_failures)
                    time.sleep(0.05)
                    continue

                consecutive_failures = 0
                jpeg = self._encode_jpeg(frame)
                self._store_frame(frame, jpeg, capture)

        except Exception as exc:
            if isinstance(exc, CameraServiceError):
                logger.warning('Camera capture failed: %s', exc)
            else:
                logger.exception('Unexpected camera capture failure')

            with self._condition:
                was_starting = was_starting or self._state == 'starting'
                if self._stop_event.is_set() or self._state == 'stopping':
                    self._state = 'stopped'
                    self._last_error = None
                else:
                    self._state = 'error'
                    self._last_error = str(exc)
                    if was_starting:
                        self._start_error = exc

                self._running = False
                self._latest_frame = None
                self._latest_jpeg = None
                self._condition.notify_all()

            self._ready_event.set()

        finally:
            if capture is not None:
                capture.release()

            with self._condition:
                if self._state == 'stopping':
                    self._state = 'stopped'
                    self._last_error = None

                self._running = False
                self._condition.notify_all()

    def _open_capture(self):
        backends = []
        if os.name == 'nt' and hasattr(cv2, 'CAP_DSHOW'):
            backends.append(cv2.CAP_DSHOW)
        backends.append(cv2.CAP_ANY)

        for backend in backends:
            capture = cv2.VideoCapture(self.config.camera_index, backend)
            if capture is not None and capture.isOpened():
                return capture

            if capture is not None:
                capture.release()

        raise CameraUnavailableError(
            f'Could not open camera index {self.config.camera_index}. '
            'Make sure the webcam is connected and not used by another app.'
        )

    def _configure_capture(self, capture) -> None:
        if self.config.width:
            capture.set(cv2.CAP_PROP_FRAME_WIDTH, self.config.width)
        if self.config.height:
            capture.set(cv2.CAP_PROP_FRAME_HEIGHT, self.config.height)
        capture.set(cv2.CAP_PROP_FPS, self.config.fps)

    def _read_first_frame(self, capture):
        for attempt in range(self.config.max_read_failures):
            if self._stop_event.is_set():
                raise CameraReadError('Camera stopped before the first frame was read')

            ok, frame = capture.read()
            if ok and frame is not None and frame.size > 0:
                return frame

            time.sleep(0.1)

        raise CameraReadError(
            f'Camera index {self.config.camera_index} opened but returned no frames'
        )

    def _encode_jpeg(self, frame) -> bytes:
        success, buffer = cv2.imencode(
            '.jpg',
            frame,
            [int(cv2.IMWRITE_JPEG_QUALITY), self.config.jpeg_quality],
        )
        if not success:
            raise CameraReadError('Could not encode a camera frame as JPEG')
        return buffer.tobytes()

    def _store_frame(self, frame, jpeg: bytes, capture) -> None:
        height, width = frame.shape[:2]
        with self._condition:
            self._latest_frame = frame.copy()
            self._latest_jpeg = jpeg
            self._frame_id += 1
            self._width = width
            self._height = height
            self._fps = capture.get(cv2.CAP_PROP_FPS) or self.config.fps
            self._condition.notify_all()
