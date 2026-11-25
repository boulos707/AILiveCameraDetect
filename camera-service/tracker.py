"""ByteTrack worker tracking and PPE violation events.

Tracking is deliberately appearance-free: only bounding-box IoU and a constant
velocity Kalman filter are used to follow each detection. Track IDs are
temporary counters that start at 1 for every camera session. They are not
faces, identities, or any form of real-person recognition.

The tracker follows ByteTrack (Zhang et al., 2022): high-confidence detections
are associated first, then low-confidence detections are associated with the
tracks that are still unmatched. This keeps a worker's ID stable while their
person box flickers between inference frames.
"""

from __future__ import annotations

import time
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Callable, Mapping, Sequence

import numpy as np

from config import TrackingConfig

Box = tuple[float, float, float, float]  # x1, y1, x2, y2


@dataclass(frozen=True)
class TrackDetection:
    """A person box handed to ByteTrack by the detector."""

    box: Box
    score: float


@dataclass(frozen=True)
class TrackAssignment:
    """Links one input detection to a temporary worker track ID."""

    index: int
    track_id: int


@dataclass(frozen=True)
class ViolationObservation:
    confidence: float
    box: dict[str, int] = field(default_factory=dict)


@dataclass(frozen=True)
class ViolationEvent:
    """Structured, per-worker PPE violation record."""

    event_id: int
    worker_id: str
    track_id: int
    violation_type: str
    timestamp: str
    confidence: float
    frames_confirmed: int
    box: dict[str, int] = field(default_factory=dict)

    def as_dict(self) -> dict:
        return {
            'event_id': self.event_id,
            'worker_id': self.worker_id,
            'track_id': self.track_id,
            'violation_type': self.violation_type,
            'timestamp': self.timestamp,
            'confidence': self.confidence,
            'frames_confirmed': self.frames_confirmed,
            'box': dict(self.box),
        }


def _iou(first: Box, second: Box) -> float:
    x1 = max(first[0], second[0])
    y1 = max(first[1], second[1])
    x2 = min(first[2], second[2])
    y2 = min(first[3], second[3])
    if x2 <= x1 or y2 <= y1:
        return 0.0
    intersection = (x2 - x1) * (y2 - y1)
    first_area = max(1.0, (first[2] - first[0]) * (first[3] - first[1]))
    second_area = max(1.0, (second[2] - second[0]) * (second[3] - second[1]))
    union = first_area + second_area - intersection
    return intersection / max(1.0, union)


def _to_xyah(box: Box) -> np.ndarray:
    width = max(0.0, box[2] - box[0])
    height = max(1e-6, box[3] - box[1])
    return np.array(
        [(box[0] + box[2]) / 2.0, (box[1] + box[3]) / 2.0, width / height, height],
        dtype=np.float64,
    )


def _box_from_state(mean: np.ndarray) -> Box:
    cx, cy, aspect, height = (float(value) for value in mean[:4])
    width = max(0.0, aspect * height)
    return (cx - width / 2.0, cy - height / 2.0, cx + width / 2.0, cy + height / 2.0)


def _linear_assignment(cost: np.ndarray) -> list[tuple[int, int]]:
    """Solve the rectangular minimum-cost assignment (Jonker-Volgenant style).

    Implemented with NumPy only so tracking works without scipy or lap.
    """
    matrix = np.asarray(cost, dtype=np.float64)
    rows, columns = matrix.shape
    if rows == 0 or columns == 0:
        return []

    transposed = rows > columns
    if transposed:
        matrix = matrix.T
        rows, columns = columns, rows

    row_potential = np.zeros(rows + 1, dtype=np.float64)
    col_potential = np.zeros(columns + 1, dtype=np.float64)
    match_row = np.zeros(columns + 1, dtype=int)
    way = np.zeros(columns + 1, dtype=int)

    for row in range(1, rows + 1):
        match_row[0] = row
        current_col = 0
        min_cost = np.full(columns + 1, np.inf)
        used = np.zeros(columns + 1, dtype=bool)

        while True:
            used[current_col] = True
            active_row = match_row[current_col]
            delta = np.inf
            next_col = 0
            for col in range(1, columns + 1):
                if used[col]:
                    continue
                value = matrix[active_row - 1, col - 1] - row_potential[active_row] - col_potential[col]
                if value < min_cost[col]:
                    min_cost[col] = value
                    way[col] = current_col
                if min_cost[col] < delta:
                    delta = min_cost[col]
                    next_col = col

            for col in range(columns + 1):
                if used[col]:
                    row_potential[match_row[col]] += delta
                    col_potential[col] -= delta
                else:
                    min_cost[col] -= delta

            current_col = next_col
            if match_row[current_col] == 0:
                break

        while True:
            previous_col = way[current_col]
            match_row[current_col] = match_row[previous_col]
            current_col = previous_col
            if current_col == 0:
                break

    matches: list[tuple[int, int]] = []
    for col in range(1, columns + 1):
        if match_row[col] == 0:
            continue
        row = match_row[col] - 1
        source_col = col - 1
        matches.append((source_col, row) if transposed else (row, source_col))
    return matches


def _match(cost: np.ndarray, threshold: float) -> tuple[list[int], list[int], list[int]]:
    """Return (row-col matches, unmatched rows, unmatched columns)."""
    matches = [
        (row, col)
        for row, col in _linear_assignment(cost)
        if cost[row, col] <= threshold + 1e-9
    ]
    matched_rows = {row for row, _ in matches}
    matched_cols = {col for _, col in matches}
    unmatched_rows = [row for row in range(cost.shape[0]) if row not in matched_rows]
    unmatched_cols = [col for col in range(cost.shape[1]) if col not in matched_cols]
    return matches, unmatched_rows, unmatched_cols


class _KalmanXYAH:
    """8-state constant-velocity filter used by ByteTrack.

    State: (center x, center y, aspect ratio, height, and their velocities).
    """

    def __init__(self) -> None:
        self._motion = np.eye(8, dtype=np.float64)
        self._motion[:4, 4:] = np.eye(4, dtype=np.float64)
        self._std_position = 1.0 / 20.0
        self._std_velocity = 1.0 / 160.0

    def initiate(self, measurement: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        mean = np.concatenate((measurement, np.zeros(4, dtype=np.float64)))
        height = max(1e-6, float(measurement[3]))
        std = np.array(
            [
                2 * self._std_position * height,
                2 * self._std_position * height,
                1e-2,
                2 * self._std_position * height,
                10 * self._std_velocity * height,
                10 * self._std_velocity * height,
                1e-5,
                10 * self._std_velocity * height,
            ],
            dtype=np.float64,
        )
        return mean, np.diag(std**2)

    def predict(self, mean: np.ndarray, covariance: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        height = max(1e-6, float(mean[3]))
        std_position = [
            self._std_position * height,
            self._std_position * height,
            1e-2,
            self._std_position * height,
        ]
        std_velocity = [
            self._std_velocity * height,
            self._std_velocity * height,
            1e-5,
            self._std_velocity * height,
        ]
        motion_cov = np.diag(np.square(np.concatenate((std_position, std_velocity))))
        predicted_mean = self._motion @ mean
        predicted_cov = self._motion @ covariance @ self._motion.T + motion_cov
        return predicted_mean, predicted_cov

    def update(
        self,
        mean: np.ndarray,
        covariance: np.ndarray,
        measurement: np.ndarray,
    ) -> tuple[np.ndarray, np.ndarray]:
        height = max(1e-6, float(mean[3]))
        std = [
            self._std_position * height,
            self._std_position * height,
            1e-1,
            self._std_position * height,
        ]
        innovation_cov = np.diag(np.square(std))
        projected_mean = mean[:4].copy()
        projected_cov = covariance[:4, :4] + innovation_cov

        try:
            gain = np.linalg.solve(projected_cov, covariance[:, :4].T).T
        except np.linalg.LinAlgError:
            gain = np.linalg.pinv(projected_cov) @ covariance[:, :4].T
            gain = gain.T

        innovation = measurement - projected_mean
        new_mean = mean + innovation @ gain.T
        new_cov = covariance - gain @ projected_cov @ gain.T
        return new_mean, new_cov


@dataclass
class _Track:
    track_id: int
    mean: np.ndarray
    covariance: np.ndarray
    box: Box
    score: float
    source_index: int
    hits: int = 1
    age: int = 0
    last_frame: int = 0
    lost: bool = False


class ByteTrack:
    """ByteTrack over person boxes, using only geometric association."""

    def __init__(self, config: TrackingConfig) -> None:
        self.config = config
        self._kalman = _KalmanXYAH()
        self._tracks: list[_Track] = []
        self._next_id = 1
        self.frame_id = 0

    @property
    def active_count(self) -> int:
        return sum(
            1
            for track in self._tracks
            if not track.lost and track.hits >= self.config.min_hits
        )

    def reset(self) -> None:
        """Forget every track. Called when a camera session starts or stops."""
        self._tracks = []
        self._next_id = 1
        self.frame_id = 0

    def update(self, detections: Sequence[TrackDetection]) -> list[TrackAssignment]:
        self.frame_id += 1
        high_indices = [
            index
            for index, detection in enumerate(detections)
            if detection.score >= self.config.track_thresh
        ]
        low_indices = [
            index
            for index, detection in enumerate(detections)
            if self.config.low_thresh <= detection.score < self.config.track_thresh
        ]
        high_tracks = [
            self._new_track(detections[index], index) for index in high_indices
        ]
        low_tracks = [
            self._new_track(detections[index], index) for index in low_indices
        ]

        for track in self._tracks:
            track.mean, track.covariance = self._kalman.predict(track.mean, track.covariance)
            track.age += 1

        pool = list(self._tracks)
        matches, unmatched_tracks, unmatched_detections = _match(
            self._distance(pool, high_tracks),
            self.config.match_thresh,
        )
        for track_index, detection_index in matches:
            self._apply_match(pool[track_index], high_tracks[detection_index])

        # Second stage: recover workers whose box dropped into the low-confidence band.
        remaining_indices = [
            index for index in unmatched_tracks if not pool[index].lost
        ]
        remaining = [pool[index] for index in remaining_indices]
        low_matches, unmatched_remaining, _ = _match(
            self._distance(remaining, low_tracks),
            0.5,
        )
        for track_index, detection_index in low_matches:
            self._apply_match(remaining[track_index], low_tracks[detection_index])
        for track_index in unmatched_remaining:
            remaining[track_index].lost = True
            remaining[track_index].last_frame = self.frame_id

        for detection_index in unmatched_detections:
            candidate = high_tracks[detection_index]
            if candidate.score >= self.config.new_track_thresh:
                candidate.track_id = self._next_id
                self._next_id += 1
                self._tracks.append(candidate)

        self._tracks = [
            track
            for track in self._tracks
            if not track.lost
            or self.frame_id - track.last_frame <= self.config.track_buffer
        ]

        return [
            TrackAssignment(index=track.source_index, track_id=track.track_id)
            for track in self._tracks
            if not track.lost and track.hits >= self.config.min_hits
        ]

    def _new_track(self, detection: TrackDetection, index: int) -> _Track:
        mean, covariance = self._kalman.initiate(_to_xyah(detection.box))
        return _Track(
            track_id=0,
            mean=mean,
            covariance=covariance,
            box=detection.box,
            score=detection.score,
            source_index=index,
            last_frame=self.frame_id,
        )

    def _distance(self, tracks: Sequence[_Track], detections: Sequence[_Track]) -> np.ndarray:
        cost = np.ones((len(tracks), len(detections)), dtype=np.float64)
        for row, track in enumerate(tracks):
            predicted_box = _box_from_state(track.mean)
            for column, detection in enumerate(detections):
                value = 1.0 - _iou(predicted_box, detection.box)
                if self.config.fuse_score:
                    value *= 1.0 - detection.score
                cost[row, column] = min(1.0, max(0.0, value))
        return cost

    def _apply_match(self, track: _Track, detection: _Track) -> None:
        track.mean, track.covariance = self._kalman.update(
            track.mean,
            track.covariance,
            _to_xyah(detection.box),
        )
        track.box = detection.box
        track.score = detection.score
        track.source_index = detection.source_index
        track.hits += 1
        track.last_frame = self.frame_id
        track.lost = False


@dataclass
class _ViolationState:
    frames: int = 0
    missing: int = 0
    active: bool = False
    confidence: float = 0.0
    box: dict[str, int] = field(default_factory=dict)
    last_event_at: float | None = None


class ViolationTracker:
    """Confirms missing-PPE signals and emits one event per violation episode."""

    def __init__(
        self,
        config: TrackingConfig,
        clock: Callable[[], float] | None = None,
    ) -> None:
        self.config = config
        self._clock = clock or time.monotonic
        self._states: dict[tuple[int, str], _ViolationState] = {}
        self._events: deque[ViolationEvent] = deque(maxlen=config.max_events)
        self._next_event_id = 1

    @property
    def events(self) -> tuple[ViolationEvent, ...]:
        return tuple(self._events)

    def reset(self) -> None:
        self._states = {}
        self._events.clear()
        self._next_event_id = 1

    def update(
        self,
        observed: Mapping[int, Mapping[str, ViolationObservation]],
        timestamp: str | None = None,
    ) -> list[ViolationEvent]:
        """Advance confirmation state with this frame's per-worker violations.

        `observed` maps a temporary track ID to its violation types and the
        strongest box/confidence seen for each type in the current frame.
        """
        now = self._clock()
        keys = set(self._states)
        keys.update((track_id, kind) for track_id, items in observed.items() for kind in items)
        stamp = timestamp or datetime.now(timezone.utc).isoformat(timespec='milliseconds')

        emitted: list[ViolationEvent] = []
        for key in keys:
            track_id, violation_type = key
            state = self._states.setdefault(key, _ViolationState())
            observation = observed.get(track_id, {}).get(violation_type)

            if observation is None:
                state.frames = 0
                state.missing += 1
                if state.missing >= self.config.clear_frames:
                    state.active = False
                    state.frames = 0
                    state.confidence = 0.0
                if state.missing > self.config.track_buffer + self.config.clear_frames:
                    del self._states[key]
                continue

            state.frames += 1
            state.missing = 0
            state.confidence = max(state.confidence, observation.confidence)
            state.box = dict(observation.box)

            if state.active or state.frames < self.config.confirm_frames:
                continue
            if (
                state.last_event_at is not None
                and now - state.last_event_at < self.config.reemit_cooldown_seconds
            ):
                continue

            event = ViolationEvent(
                event_id=self._next_event_id,
                worker_id=f'worker-{track_id:03d}',
                track_id=track_id,
                violation_type=violation_type,
                timestamp=stamp,
                confidence=round(state.confidence, 3),
                frames_confirmed=state.frames,
                box=dict(state.box),
            )
            self._next_event_id += 1
            self._events.append(event)
            emitted.append(event)
            state.active = True
            state.frames = 0
            state.confidence = 0.0
            state.last_event_at = now

        return emitted
