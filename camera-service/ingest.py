"""Publish confirmed violation events to the Laravel API.

The camera service has no database and no Laravel dependencies. This module is
a small background publisher: it watches the in-memory event buffer, posts new
events in batches to an HTTP ingest endpoint, and retries failed batches. If
the publisher is disabled or Laravel is offline, detection and streaming keep
working exactly as before.
"""

from __future__ import annotations

import json
import logging
import threading
import time
from dataclasses import dataclass
from typing import Any, Callable
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from config import IngestConfig

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class IngestStatus:
    """Serializable snapshot of the publisher state."""

    enabled: bool
    endpoint: str
    pending: int
    sent: int
    failed: int
    batches: int
    last_error: str | None
    last_sent_at: str | None

    def as_dict(self) -> dict[str, Any]:
        return {
            'enabled': self.enabled,
            'endpoint': self.endpoint,
            'pending': self.pending,
            'sent': self.sent,
            'failed': self.failed,
            'batches': self.batches,
            'last_error': self.last_error,
            'last_sent_at': self.last_sent_at,
        }


class EventPublisher:
    """Background worker that forwards new violation events to Laravel."""

    def __init__(
        self,
        config: IngestConfig,
        detector: Any,
        session_reference: Callable[[], str] | None = None,
    ) -> None:
        self.config = config
        self._detector = detector
        self._session_reference = session_reference or (lambda: config.camera_name)
        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._seen: set[tuple[int, str, str]] = set()
        self._queue: list[dict[str, Any]] = []
        self._sent = 0
        self._failed = 0
        self._batches = 0
        self._last_error: str | None = None
        self._last_sent_at: str | None = None

    def start(self) -> bool:
        """Start the publisher. Returns False when forwarding is disabled."""
        if not self.config.enabled:
            return False
        if not self.config.api_key:
            logger.warning(
                'Violation event forwarding is enabled but %s is empty; '
                'the publisher will not start',
                'LARAVEL_INGEST_API_KEY',
            )
            return False
        if self._thread is not None and self._thread.is_alive():
            return True

        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._run,
            name='violation-event-publisher',
            daemon=True,
        )
        self._thread.start()
        logger.info(
            'Forwarding violation events to %s (camera %s)',
            self.config.url,
            self.config.camera_name,
        )
        return True

    def stop(self) -> None:
        self._stop_event.set()
        thread = self._thread
        if thread is not None and thread.is_alive() and thread is not threading.current_thread():
            thread.join(timeout=max(2.0, self.config.timeout))

    def status(self) -> IngestStatus:
        with self._lock:
            return IngestStatus(
                enabled=self.config.enabled and bool(self.config.api_key),
                endpoint=self.config.url,
                pending=len(self._queue),
                sent=self._sent,
                failed=self._failed,
                batches=self._batches,
                last_error=self._last_error,
                last_sent_at=self._last_sent_at,
            )

    def collect(self) -> int:
        """Queue events that have not been forwarded yet."""
        events = getattr(self._detector, 'events', ()) or ()
        added = 0
        with self._lock:
            for event in events:
                payload = event.as_dict() if hasattr(event, 'as_dict') else dict(event)
                key = (
                    int(payload.get('event_id', 0)),
                    str(payload.get('timestamp', '')),
                    str(payload.get('violation_type', '')),
                )
                if key in self._seen:
                    continue
                self._seen.add(key)
                self._queue.append(payload)
                added += 1
        return added

    def flush(self) -> int:
        """Post one batch. Returns the number of successfully forwarded events."""
        with self._lock:
            if not self._queue:
                return 0
            batch = self._queue[: self.config.batch_size]
            queued = list(self._queue)

        payload = {
            'session': {
                'reference': self._session_reference(),
                'name': self.config.camera_name,
                'location': self.config.camera_location,
            },
            'events': batch,
        }

        try:
            self._post(payload)
        except Exception as exc:  # network/HTTP failures must not stop detection
            with self._lock:
                self._failed += len(batch)
                self._last_error = str(exc)
                # Keep the whole queue so a failed batch is retried in order.
                self._queue = queued
            logger.warning('Could not forward %s violation events: %s', len(batch), exc)
            return 0

        with self._lock:
            delivered = {self._event_key(item) for item in batch}
            self._queue = [item for item in self._queue if self._event_key(item) not in delivered]
            self._sent += len(batch)
            self._batches += 1
            self._last_error = None
            self._last_sent_at = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
        return len(batch)

    def _run(self) -> None:
        while not self._stop_event.wait(self.config.interval):
            try:
                self.collect()
                self.flush()
            except Exception:
                # A bug in the publisher must never take down the camera thread.
                logger.exception('Violation event publisher failed')

    def _post(self, payload: dict[str, Any]) -> None:
        body = json.dumps(payload).encode('utf-8')
        request = Request(
            self.config.url,
            data=body,
            method='POST',
            headers={
                'Content-Type': 'application/json',
                'Accept': 'application/json',
                'X-Ingest-Key': self.config.api_key,
            },
        )
        with urlopen(request, timeout=self.config.timeout) as response:
            status = getattr(response, 'status', 200)
            if status >= 300:
                raise HTTPError(self.config.url, status, 'Unexpected response', {}, None)
            # Drain the response so the connection can be reused/closed cleanly.
            response.read()

    @staticmethod
    def _event_key(event: dict[str, Any]) -> tuple[int, str, str]:
        return (
            int(event.get('event_id', 0)),
            str(event.get('timestamp', '')),
            str(event.get('violation_type', '')),
        )
