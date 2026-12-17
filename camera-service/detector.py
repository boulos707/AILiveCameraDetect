import importlib.util
import logging
import threading
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, Iterable

import cv2
import numpy as np

from config import DetectionConfig, TrackingConfig
from tracker import (
    ByteTrack,
    TrackDetection,
    ViolationEvent,
    ViolationObservation,
    ViolationTracker,
)
from errors import (
    DetectionError,
    ModelFrameworkUnavailableError,
    ModelLoadError,
    ModelWeightsMissingError,
)

logger = logging.getLogger(__name__)

CLASS_COLORS: dict[str, tuple[int, int, int]] = {
    'person': (239, 83, 80),
    'gloves': (76, 175, 80),
    'masks': (66, 135, 245),
    'hairnets': (255, 183, 48),
}
VIOLATION_COLOR = (0, 0, 255)
VIOLATION_LABELS = {
    'gloves': 'NO-Gloves',
    'masks': 'NO-Mask',
    'hairnets': 'NO-Hairnet',
}
VIOLATION_PRIORITY = {
    'NO-Mask': 2,
    'NO-Gloves': 1,
    'NO-Hairnet': 0,
}

MODEL_FILES: tuple[tuple[str, str], ...] = (
    ('person', 'person-yolo11n.pt'),
    ('hairnet_gloves', 'hairnet-gloves-v6.pt'),
    ('kitchen_mask', 'kitchen-safety.pt'),
    ('construction_ppe', 'ppe-detection-yolov8m.pt'),
)

# The hairnet/gloves checkpoint is by far the slowest, so it runs smaller.
# The construction PPE checkpoint must keep full resolution: at 320px it stops
# producing its NO-Mask class entirely on a live webcam frame.
PPE_MODEL_KEYS = frozenset({'hairnet_gloves'})

CONFIDENCE_CAPS: dict[str, float | None] = {
    'person': None,
    'hairnet_gloves': 0.50,
    'kitchen_mask': None,
    'construction_ppe': 0.50,
}

PRESENCE_CLASSES: dict[str, dict[str, str]] = {
    'person': {'person': 'person'},
    'hairnet_gloves': {'glove': 'gloves', 'hairnet': 'hairnets'},
    'kitchen_mask': {'mask': 'masks'},
    'construction_ppe': {'gloves': 'gloves', 'mask': 'masks'},
}

ABSENCE_CLASSES: dict[str, dict[str, str]] = {
    'hairnet_gloves': {
        'bare_hand': 'gloves',
        'bare_hair': 'hairnets',
    },
    'kitchen_mask': {'no_mask': 'masks'},
    'construction_ppe': {
        'no_gloves': 'gloves',
        'no_mask': 'masks',
    },
}


@dataclass(frozen=True)
class BoundingBox:
    x1: int
    y1: int
    x2: int
    y2: int

    @property
    def width(self) -> int:
        return max(0, self.x2 - self.x1)

    @property
    def height(self) -> int:
        return max(0, self.y2 - self.y1)


@dataclass(frozen=True)
class Detection:
    class_name: str
    confidence: float
    box: BoundingBox
    source_class: str = ''
    track_id: int | None = None


@dataclass(frozen=True)
class DetectionResult:
    detections: tuple[Detection, ...] = ()
    violations: tuple[Detection, ...] = ()
    events: tuple[ViolationEvent, ...] = ()
    tracked_workers: int = 0

    def as_dict(self) -> dict:
        def serialise(items: tuple[Detection, ...]) -> list[dict]:
            return [
                {
                    'class': item.class_name,
                    'confidence': item.confidence,
                    'source': item.source_class,
                    'worker_id': (
                        f'worker-{item.track_id:03d}'
                        if item.track_id is not None
                        else None
                    ),
                    'box': {
                        'x1': item.box.x1,
                        'y1': item.box.y1,
                        'x2': item.box.x2,
                        'y2': item.box.y2,
                    },
                }
                for item in items
            ]

        return {
            'detections': serialise(self.detections),
            'violations': serialise(self.violations),
            'tracked_workers': self.tracked_workers,
            'events': [event.as_dict() for event in self.events],
        }


def _normalise(raw_name: object) -> str:
    return str(raw_name or '').strip().lower().replace('-', '_').replace(' ', '_')


def _to_numpy(value: Any) -> np.ndarray | None:
    if value is None:
        return None
    if hasattr(value, 'detach'):
        value = value.detach()
    if hasattr(value, 'cpu'):
        value = value.cpu()
    if hasattr(value, 'numpy'):
        try:
            value = value.numpy()
        except (RuntimeError, TypeError):
            pass
    return np.asarray(value)


def _center(box: BoundingBox) -> tuple[float, float]:
    return (box.x1 + box.x2) / 2.0, (box.y1 + box.y2) / 2.0


def _iou(first: BoundingBox | Detection, second: BoundingBox | Detection) -> float:
    # Accept either a raw box or a Detection so suppression code stays simple.
    first_box = getattr(first, 'box', first)
    second_box = getattr(second, 'box', second)
    x1 = max(first_box.x1, second_box.x1)
    y1 = max(first_box.y1, second_box.y1)
    x2 = min(first_box.x2, second_box.x2)
    y2 = min(first_box.y2, second_box.y2)
    if x2 <= x1 or y2 <= y1:
        return 0.0

    intersection = (x2 - x1) * (y2 - y1)
    first_area = max(1, first_box.width * first_box.height)
    second_area = max(1, second_box.width * second_box.height)
    union = first_area + second_area - intersection
    return intersection / max(1, union)


def _owner_person(box: BoundingBox, persons: tuple[Detection, ...]) -> Detection | None:
    """Find the person whose expanded box best contains a PPE box."""
    cx, cy = _center(box)
    best: Detection | None = None
    best_distance = float('inf')
    best_area = float('inf')

    for person in persons:
        pb = person.box
        pad_x = max(16.0, pb.width * 0.15)
        pad_y = max(16.0, pb.height * 0.15)

        if (
            pb.x1 - pad_x <= cx <= pb.x2 + pad_x
            and pb.y1 - pad_y <= cy <= pb.y2 + pad_y
        ):
            distance = 0.0
        else:
            nearest_x = min(max(cx, pb.x1), pb.x2)
            nearest_y = min(max(cy, pb.y1), pb.y2)
            dx = (cx - nearest_x) / max(1, pb.width)
            dy = (cy - nearest_y) / max(1, pb.height)
            distance = dx * dx + dy * dy

        area = pb.width * pb.height
        if distance < best_distance or (
            distance == best_distance and area < best_area
        ):
            best = person
            best_distance = distance
            best_area = area

    if best is None or best_distance > 0.5:
        return None
    return best


def _region_allowed(class_name: str, box: BoundingBox, person: Detection) -> bool:
    """Reject PPE signals that land in an implausible part of a person."""
    pb = person.box
    if pb.width <= 0 or pb.height <= 0:
        return False

    cx, cy = _center(box)
    rx = (cx - pb.x1) / pb.width
    ry = (cy - pb.y1) / pb.height

    if class_name == 'person':
        return True

    if class_name in ('hairnets', 'NO-Hairnet'):
        # Hairnets belong on/above the head, not on the face or mouth.
        return 0.05 <= rx <= 0.95 and -0.05 <= ry <= 0.32

    if class_name in ('masks', 'NO-Mask'):
        # Face/mouth region. Person boxes often start level with the mask,
        # so allow detections near the very top of the box.
        return 0.10 <= rx <= 0.90 and 0.02 <= ry <= 0.55

    if class_name in ('gloves', 'NO-Gloves'):
        # Hands are usually in the lower half or at the sides.
        return 0.0 <= rx <= 1.0 and 0.35 <= ry <= 1.05

    return True


def _is_plausible(item: Detection, persons: tuple[Detection, ...]) -> bool:
    owner = _owner_person(item.box, persons)
    return owner is not None and _region_allowed(item.class_name, item.box, owner)


def _suppress_duplicates(
    detections: tuple[Detection, ...],
    threshold: float = 0.5,
) -> tuple[Detection, ...]:
    """Keep only the highest-confidence box per overlapping class."""
    buckets: dict[str, list[Detection]] = {}
    kept: list[Detection] = []

    for detection in sorted(detections, key=lambda d: d.confidence, reverse=True):
        bucket = buckets.setdefault(detection.class_name, [])
        if any(_iou(detection, previous) > threshold for previous in bucket):
            continue
        bucket.append(detection)
        kept.append(detection)

    return tuple(sorted(kept, key=lambda d: (d.class_name, d.box.x1, d.box.y1)))


def _violation_priority(violation: Detection) -> tuple[int, float]:
    return VIOLATION_PRIORITY.get(violation.class_name, 0), violation.confidence


def _resolve_overlapping_violations(
    violations: tuple[Detection, ...],
) -> tuple[Detection, ...]:
    """Prefer one plausible violation when two red boxes overlap heavily."""
    kept: list[Detection] = []

    for violation in sorted(violations, key=_violation_priority, reverse=True):
        conflict = next(
            (item for item in kept if _iou(violation, item) > 0.15),
            None,
        )
        if conflict is None:
            kept.append(violation)
            continue

        if _violation_priority(violation) > _violation_priority(conflict):
            kept.remove(conflict)
            kept.append(violation)

    return tuple(sorted(kept, key=lambda d: (d.class_name, d.box.x1, d.box.y1)))


class PPEDetector:
    """Runs the existing purpose-trained YOLO checkpoints on webcam frames.

    No model is trained or replaced here. The four checkpoints are the ones in
    the sibling AIPoweredKitchen project; each contributes the classes it was
    trained for. Absence classes such as ``Bare Hand`` or ``NO-Mask`` are
    returned as violation signals instead of normal detections.
    """

    def __init__(
        self,
        config: DetectionConfig,
        tracking: TrackingConfig | None = None,
    ) -> None:
        self.config = config
        self.tracking = tracking or TrackingConfig()
        self._models: dict[str, Any] = {}
        self._last_error: str | None = None
        self._lock = threading.Lock()
        self._tracker_lock = threading.Lock()
        self._byte_track = ByteTrack(self.tracking)
        self._violation_tracker = ViolationTracker(self.tracking)

    @property
    def enabled(self) -> bool:
        return self.config.enabled

    @property
    def events(self) -> tuple[ViolationEvent, ...]:
        return self._violation_tracker.events

    def reset_tracking(self) -> None:
        """Forget temporary worker IDs between camera sessions."""
        with self._tracker_lock:
            self._byte_track.reset()
            self._violation_tracker.reset()

    @property
    def interval(self) -> float:
        return 1.0 / max(self.config.infer_fps, 0.1)

    def model_paths(self) -> dict[str, Path]:
        return {
            key: self.config.weights_dir / filename
            for key, filename in MODEL_FILES
        }

    def status(self) -> dict:
        paths = self.model_paths()
        missing = [str(path) for path in paths.values() if not path.is_file()]
        framework_available = importlib.util.find_spec('ultralytics') is not None

        if not self.config.enabled:
            state = 'disabled'
        elif self._last_error and not self._models:
            state = 'error'
        elif missing:
            state = 'missing_weights'
        elif not framework_available:
            state = 'framework_unavailable'
        elif not self._models:
            state = 'ready'
        else:
            state = 'loaded'

        return {
            'state': state,
            'enabled': self.config.enabled,
            'model_loaded': bool(self._models),
            'weights_dir': str(self.config.weights_dir),
            'weights_available': not missing,
            'missing_weights': missing,
            'classes': ['person', 'gloves', 'masks', 'hairnets'],
            'missing_ppe_supported': True,
            'confidence': self.config.confidence,
            'absence_confidence': self.config.absence_confidence,
            'iou': self.config.iou,
            'image_size': self.config.image_size,
            'ppe_image_size': self.config.ppe_image_size,
            'device': self.config.device,
            'infer_fps': self.config.infer_fps,
            'parallel_inference': self.config.parallel_inference,
            'spatial_filter': self.config.spatial_filter,
            'tracking': {
                'algorithm': 'ByteTrack',
                'enabled': self.tracking.enabled,
                'confirm_frames': self.tracking.confirm_frames,
                'clear_frames': self.tracking.clear_frames,
                'track_buffer': self.tracking.track_buffer,
                'min_hits': self.tracking.min_hits,
                'active_workers': self._byte_track.active_count,
                'events_recorded': len(self._violation_tracker.events),
                'privacy': 'temporary box IDs only; no facial recognition',
            },
            'last_error': self._last_error,
        }

    def load(self) -> dict[str, Any]:
        if not self.config.enabled:
            return {}
        if self._models:
            return self._models

        with self._lock:
            if self._models:
                return self._models

            try:
                from ultralytics import YOLO
            except ImportError as exc:
                error = ModelFrameworkUnavailableError(
                    'ultralytics is required for YOLO detection. '
                    'Install camera-service/requirements.txt.'
                )
                self._last_error = str(error)
                raise error from exc

            paths = self.model_paths()
            missing = [str(path) for path in paths.values() if not path.is_file()]
            if missing:
                error = ModelWeightsMissingError(
                    'Existing YOLO weights are missing: ' + ', '.join(missing)
                )
                self._last_error = str(error)
                raise error

            loaded: dict[str, Any] = {}
            for key, path in paths.items():
                try:
                    loaded[key] = YOLO(str(path))
                except Exception as exc:
                    error = ModelLoadError(f'Failed to load {key} YOLO weights: {exc}')
                    self._last_error = str(error)
                    logger.exception('Failed to load YOLO weights from %s', path)
                    raise error from exc

            self._models = loaded
            self._last_error = None
            logger.info('Loaded %s existing YOLO checkpoints', len(loaded))
            return loaded

    def _image_size_for(self, key: str) -> int:
        return self.config.ppe_image_size if key in PPE_MODEL_KEYS else self.config.image_size

    def _infer_all(self, frame: np.ndarray) -> list[tuple[str, list]]:
        models = self.load()
        base_threshold = min(self.config.confidence, self.config.absence_confidence)
        tasks: list[tuple[str, Any, float, int]] = []

        for key, model in models.items():
            cap = CONFIDENCE_CAPS.get(key)
            threshold = min(base_threshold, cap) if cap is not None else base_threshold
            tasks.append((key, model, threshold, self._image_size_for(key)))

        if self.config.parallel_inference and len(tasks) > 1:
            with ThreadPoolExecutor(max_workers=len(tasks)) as pool:
                futures = [
                    pool.submit(self._boxes, model, frame, threshold, image_size)
                    for _, model, threshold, image_size in tasks
                ]
                return [
                    (key, future.result())
                    for (key, _, _, _), future in zip(tasks, futures)
                ]

        return [
            (key, self._boxes(model, frame, threshold, image_size))
            for key, model, threshold, image_size in tasks
        ]

    def predict(self, frame: np.ndarray, *, track: bool = True) -> DetectionResult:
        """Detect PPE signals in one frame.

        ``track=False`` is used for uploaded images: it skips ByteTrack and the
        violation-event buffer entirely, so a one-off image cannot change live
        worker IDs, events, or downstream Laravel reports.
        """
        if not self.config.enabled:
            return DetectionResult()

        detections: list[Detection] = []
        violations: list[Detection] = []

        for key, boxes in self._infer_all(frame):
            for raw_name, score, box in boxes:
                name = _normalise(raw_name)

                present_class = PRESENCE_CLASSES.get(key, {}).get(name)
                if present_class is not None:
                    if score < self.config.confidence:
                        continue
                    detections.append(
                        Detection(
                            class_name=present_class,
                            confidence=score,
                            box=box,
                            source_class=str(raw_name),
                        )
                    )
                    continue

                missing_item = ABSENCE_CLASSES.get(key, {}).get(name)
                if missing_item is not None:
                    if score < self.config.absence_confidence:
                        continue
                    violations.append(
                        Detection(
                            class_name=VIOLATION_LABELS[missing_item],
                            confidence=score,
                            box=box,
                            source_class=str(raw_name),
                        )
                    )

        detection_tuple = tuple(detections)
        violation_tuple = tuple(violations)

        if self.config.spatial_filter:
            persons = tuple(d for d in detections if d.class_name == 'person')
            if not persons:
                # Fall back to frame-relative regions when the person model misses,
                # so a face-only view can still show plausible PPE signals.
                height, width = frame.shape[:2]
                persons = (
                    Detection(
                        class_name='person',
                        confidence=1.0,
                        box=BoundingBox(x1=0, y1=0, x2=width, y2=height),
                    ),
                )

            detection_tuple = tuple(
                d
                for d in detections
                if d.class_name == 'person' or _is_plausible(d, persons)
            )
            violation_tuple = tuple(
                v for v in violations if _is_plausible(v, persons)
            )

        self._last_error = None
        result = DetectionResult(
            detections=_suppress_duplicates(detection_tuple),
            violations=_resolve_overlapping_violations(violation_tuple),
        )
        if not track or not self.tracking.enabled:
            return result
        return self._track(result)

    def _track(self, result: DetectionResult) -> DetectionResult:
        """Attach temporary worker IDs, PPE owners, and confirmed events."""
        person_indices = [
            index
            for index, detection in enumerate(result.detections)
            if detection.class_name == 'person'
        ]
        inputs = [
            TrackDetection(
                box=(
                    result.detections[index].box.x1,
                    result.detections[index].box.y1,
                    result.detections[index].box.x2,
                    result.detections[index].box.y2,
                ),
                score=result.detections[index].confidence,
            )
            for index in person_indices
        ]

        with self._tracker_lock:
            assignments = self._byte_track.update(inputs)
            person_ids = {
                assignment.index: assignment.track_id for assignment in assignments
            }
            ids = {
                person_indices[person_index]: track_id
                for person_index, track_id in person_ids.items()
            }
            tracked_persons = tuple(
                replace(result.detections[index], track_id=track_id)
                for index, track_id in ids.items()
            )

            detections = [
                replace(detection, track_id=ids[index])
                if detection.class_name == 'person' and index in ids
                else detection
                for index, detection in enumerate(result.detections)
            ]
            for index, detection in enumerate(detections):
                if detection.class_name == 'person' or detection.track_id is not None:
                    continue
                owner = _owner_person(detection.box, tracked_persons)
                if owner is not None and owner.track_id is not None:
                    detections[index] = replace(detection, track_id=owner.track_id)

            observed: dict[int, dict[str, ViolationObservation]] = {}
            violations: list[Detection] = []
            for violation in result.violations:
                owner = _owner_person(violation.box, tracked_persons)
                if owner is None or owner.track_id is None:
                    violations.append(violation)
                    continue
                violations.append(replace(violation, track_id=owner.track_id))
                box = {
                    'x1': violation.box.x1,
                    'y1': violation.box.y1,
                    'x2': violation.box.x2,
                    'y2': violation.box.y2,
                }
                current_items = observed.setdefault(owner.track_id, {})
                current = current_items.get(violation.class_name)
                if current is None or violation.confidence > current.confidence:
                    current_items[violation.class_name] = ViolationObservation(
                        confidence=violation.confidence,
                        box=box,
                    )

            events = tuple(self._violation_tracker.update(observed))

        return DetectionResult(
            detections=tuple(detections),
            violations=tuple(violations),
            events=events,
            tracked_workers=len(ids),
        )

    def _boxes(
        self,
        model: Any,
        frame: np.ndarray,
        confidence: float,
        image_size: int,
    ) -> Iterable[tuple[str, float, BoundingBox]]:
        try:
            results = model.predict(
                source=frame,
                conf=confidence,
                iou=self.config.iou,
                imgsz=image_size,
                device=self.config.device,
                verbose=False,
            )
        except DetectionError:
            raise
        except Exception as exc:
            error = DetectionError(f'YOLO inference failed: {exc}')
            self._last_error = str(error)
            logger.exception('YOLO inference failed')
            raise error from exc

        boxes: list[tuple[str, float, BoundingBox]] = []
        for result in results or []:
            raw_boxes = getattr(result, 'boxes', None)
            if raw_boxes is None:
                continue

            xyxy = _to_numpy(getattr(raw_boxes, 'xyxy', None))
            if xyxy is None or xyxy.size == 0:
                continue
            xyxy = np.atleast_2d(xyxy)

            scores = _to_numpy(getattr(raw_boxes, 'conf', None))
            classes = _to_numpy(getattr(raw_boxes, 'cls', None))
            scores = np.ones(len(xyxy)) if scores is None else scores
            classes = np.zeros(len(xyxy)) if classes is None else classes

            names = getattr(model, 'names', {})
            for index in range(len(xyxy)):
                score = float(np.asarray(scores).reshape(-1)[index])
                if score < confidence:
                    continue

                class_id = int(np.asarray(classes).reshape(-1)[index])
                raw_name = (
                    names.get(class_id, class_id)
                    if isinstance(names, dict)
                    else class_id
                )
                x1, y1, x2, y2 = (
                    int(round(float(value))) for value in xyxy[index][:4]
                )
                boxes.append(
                    (
                        str(raw_name),
                        round(score, 4),
                        BoundingBox(x1=x1, y1=y1, x2=x2, y2=y2),
                    )
                )

        return boxes


def annotate_frame(frame: np.ndarray, result: DetectionResult) -> np.ndarray:
    """Draw labelled boxes for detections and missing-PPE signals."""
    annotated = frame.copy()

    for detection in result.detections:
        color = CLASS_COLORS.get(detection.class_name, (158, 158, 158))
        _draw_box(annotated, detection, color)

    for violation in result.violations:
        _draw_box(annotated, violation, VIOLATION_COLOR)

    return annotated


def _draw_box(frame: np.ndarray, detection: Detection, bgr_color: tuple[int, int, int]) -> None:
    box = detection.box
    cv2.rectangle(
        frame,
        (box.x1, box.y1),
        (box.x2, box.y2),
        bgr_color,
        2,
    )

    label = f'{detection.class_name} {detection.confidence:.2f}'
    if detection.track_id is not None:
        label = f'worker-{detection.track_id:03d} {label}'
    label_top = box.y1 - 8 if box.y1 >= 20 else box.y2 + 20
    cv2.putText(
        frame,
        label,
        (box.x1, label_top),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.5,
        (0, 0, 0),
        3,
        cv2.LINE_AA,
    )
    cv2.putText(
        frame,
        label,
        (box.x1, label_top),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.5,
        bgr_color,
        1,
        cv2.LINE_AA,
    )
