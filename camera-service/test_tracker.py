"""Unit tests for ByteTrack worker tracking and violation events.

Run with: python test_tracker.py
"""

import itertools
import unittest

import numpy as np

from config import DetectionConfig, TrackingConfig
from detector import BoundingBox, PPEDetector
from tracker import (
    ByteTrack,
    TrackDetection,
    ViolationObservation,
    ViolationTracker,
    _linear_assignment,
)


class AssignmentTests(unittest.TestCase):
    def test_hungarian_matches_minimum_cost(self) -> None:
        rng = np.random.default_rng(7)
        for shape in ((4, 6), (6, 4)):
            for _ in range(20):
                cost = rng.random(shape)
                matches = _linear_assignment(cost)
                total = sum(cost[row, col] for row, col in matches)

                rows, columns = cost.shape
                if rows <= columns:
                    best = min(
                        sum(cost[row, col] for row, col in enumerate(permutation))
                        for permutation in itertools.permutations(range(columns), rows)
                    )
                else:
                    best = min(
                        sum(cost[row, col] for col, row in enumerate(permutation))
                        for permutation in itertools.permutations(range(rows), columns)
                    )
                self.assertAlmostEqual(total, best)
                self.assertEqual(len({row for row, _ in matches}), min(rows, columns))
                self.assertEqual(len({col for _, col in matches}), min(rows, columns))


class ByteTrackTests(unittest.TestCase):
    def test_same_worker_keeps_id_across_frames(self) -> None:
        tracker = ByteTrack(TrackingConfig(min_hits=1, fuse_score=False))
        first = tracker.update([TrackDetection((100, 100, 200, 300), 0.9)])
        second = tracker.update([TrackDetection((105, 102, 205, 302), 0.9)])
        third = tracker.update([TrackDetection((110, 104, 210, 304), 0.9)])

        self.assertEqual([a.track_id for a in first], [1])
        self.assertEqual([a.track_id for a in second], [1])
        self.assertEqual([a.track_id for a in third], [1])

    def test_separate_workers_get_separate_temporary_ids(self) -> None:
        tracker = ByteTrack(TrackingConfig(min_hits=1, fuse_score=False))
        detections = [
            TrackDetection((100, 100, 200, 300), 0.9),
            TrackDetection((400, 100, 500, 300), 0.9),
        ]
        first = tracker.update(detections)
        self.assertEqual(len({a.track_id for a in first}), 2)

        # Detection order changes, but each box keeps its own ID.
        second = tracker.update(list(reversed(detections)))
        by_index = {a.index: a.track_id for a in second}
        self.assertEqual(by_index[0], first[1].track_id)
        self.assertEqual(by_index[1], first[0].track_id)

    def test_low_confidence_detection_keeps_existing_id(self) -> None:
        tracker = ByteTrack(TrackingConfig(min_hits=1, fuse_score=False))
        first = tracker.update([TrackDetection((100, 100, 200, 300), 0.9)])
        second = tracker.update([TrackDetection((100, 100, 200, 300), 0.2)])

        self.assertEqual([a.track_id for a in first], [1])
        self.assertEqual([a.track_id for a in second], [1])

    def test_new_track_needs_confirmation_hits(self) -> None:
        tracker = ByteTrack(TrackingConfig(min_hits=2, fuse_score=False))
        self.assertEqual(tracker.update([TrackDetection((10, 10, 60, 120), 0.9)]), [])
        self.assertEqual(len(tracker.update([TrackDetection((10, 10, 60, 120), 0.9)])), 1)

    def test_reset_clears_temporary_ids(self) -> None:
        tracker = ByteTrack(TrackingConfig(min_hits=1, fuse_score=False))
        tracker.update([TrackDetection((10, 10, 60, 120), 0.9)])
        tracker.reset()
        assigned = tracker.update([TrackDetection((10, 10, 60, 120), 0.9)])
        self.assertEqual([a.track_id for a in assigned], [1])


class ViolationEventTests(unittest.TestCase):
    def test_confirmation_and_single_event_per_episode(self) -> None:
        now = [0.0]
        config = TrackingConfig(confirm_frames=2, clear_frames=2, reemit_cooldown_seconds=30)
        tracker = ViolationTracker(config, clock=lambda: now[0])
        observed = {1: {'NO-Mask': ViolationObservation(0.72)}}

        self.assertEqual(tracker.update(observed, 't1'), [])
        events = tracker.update(observed, 't2')
        self.assertEqual(len(events), 1)
        event = events[0]
        self.assertEqual(event.worker_id, 'worker-001')
        self.assertEqual(event.violation_type, 'NO-Mask')
        self.assertEqual(event.timestamp, 't2')
        self.assertAlmostEqual(event.confidence, 0.72)
        self.assertEqual(event.frames_confirmed, 2)
        self.assertEqual(tracker.update(observed, 't3'), [])
        self.assertEqual(tracker.update(observed, 't4'), [])

        payload = event.as_dict()
        for field in ('worker_id', 'violation_type', 'timestamp', 'confidence'):
            self.assertIn(field, payload)

    def test_event_requires_violation_to_clear_before_repeating(self) -> None:
        now = [0.0]
        config = TrackingConfig(confirm_frames=2, clear_frames=2, reemit_cooldown_seconds=30)
        tracker = ViolationTracker(config, clock=lambda: now[0])
        observed = {1: {'NO-Gloves': ViolationObservation(0.6)}}
        empty: dict = {}

        tracker.update(observed)
        self.assertEqual(len(tracker.update(observed)), 1)
        tracker.update(observed)
        tracker.update(empty)  # active stays latched through a one-frame dropout
        tracker.update(observed)
        self.assertEqual(len(tracker.events), 1)

        tracker.update(empty)
        tracker.update(empty)  # violation cleared
        tracker.update(observed)
        self.assertEqual(tracker.update(observed), [])  # cooldown still active
        self.assertEqual(len(tracker.events), 1)

        now[0] = 40.0
        reissued = tracker.update(observed)
        self.assertEqual(len(reissued), 1)  # cooldown expired while re-detected
        self.assertEqual(tracker.update(observed), [])
        self.assertEqual(len(tracker.events), 2)

    def test_missing_gloves_mask_and_hairnet_are_separate_events(self) -> None:
        tracker = ViolationTracker(
            TrackingConfig(confirm_frames=1, clear_frames=1, reemit_cooldown_seconds=0),
            clock=lambda: 0.0,
        )
        observed = {
            3: {
                'NO-Gloves': ViolationObservation(0.5),
                'NO-Mask': ViolationObservation(0.8),
                'NO-Hairnet': ViolationObservation(0.6),
            }
        }
        events = tracker.update(observed)
        self.assertEqual(
            {event.violation_type for event in events},
            {'NO-Gloves', 'NO-Mask', 'NO-Hairnet'},
        )
        self.assertTrue(all(event.worker_id == 'worker-003' for event in events))


class DetectorTrackingTests(unittest.TestCase):
    def test_ppe_is_associated_with_correct_tracked_worker(self) -> None:
        detector = PPEDetector(
            DetectionConfig(spatial_filter=False),
            TrackingConfig(confirm_frames=2, reemit_cooldown_seconds=30),
        )
        frame = np.zeros((480, 640, 3), dtype=np.uint8)

        def fake_infer(_frame):
            return [
                ('person', [('person', 0.9, BoundingBox(100, 100, 200, 400))]),
                (
                    'hairnet_gloves',
                    [
                        ('glove', 0.85, BoundingBox(110, 300, 150, 380)),
                        ('bare_hand', 0.8, BoundingBox(160, 300, 195, 380)),
                    ],
                ),
                ('kitchen_mask', [('no_mask', 0.7, BoundingBox(120, 110, 180, 170))]),
                ('construction_ppe', []),
            ]

        detector._infer_all = fake_infer  # type: ignore[method-assign]

        first = detector.predict(frame)
        second = detector.predict(frame)
        third = detector.predict(frame)
        fourth = detector.predict(frame)

        self.assertEqual(first.tracked_workers, 0)  # track needs 2 hits
        self.assertEqual(second.tracked_workers, 1)
        self.assertEqual(third.tracked_workers, 1)

        person = next(d for d in third.detections if d.class_name == 'person')
        gloves = next(d for d in third.detections if d.class_name == 'gloves')
        mask_violation = next(d for d in third.violations if d.class_name == 'NO-Mask')
        self.assertEqual(person.track_id, 1)
        self.assertEqual(gloves.track_id, person.track_id)
        self.assertEqual(mask_violation.track_id, person.track_id)

        self.assertEqual(
            {event.violation_type for event in third.events},
            {'NO-Gloves', 'NO-Mask'},
        )
        self.assertTrue(all(event.worker_id == 'worker-001' for event in third.events))
        self.assertEqual(fourth.events, ())  # no duplicate for the same episode

        payload = third.as_dict()
        self.assertEqual(payload['tracked_workers'], 1)
        self.assertEqual(len(payload['events']), 2)

    def test_two_workers_keep_separate_ppe_ownership(self) -> None:
        detector = PPEDetector(
            DetectionConfig(spatial_filter=False),
            TrackingConfig(min_hits=1, confirm_frames=1, reemit_cooldown_seconds=0),
        )
        frame = np.zeros((480, 640, 3), dtype=np.uint8)
        detector._infer_all = lambda _frame: [  # type: ignore[method-assign]
            (
                'person',
                [
                    ('person', 0.9, BoundingBox(100, 100, 200, 400)),
                    ('person', 0.9, BoundingBox(400, 100, 500, 400)),
                ],
            ),
            (
                'hairnet_gloves',
                [('bare_hand', 0.8, BoundingBox(110, 300, 150, 380))],
            ),
            (
                'kitchen_mask',
                [('no_mask', 0.7, BoundingBox(420, 110, 480, 170))],
            ),
            ('construction_ppe', []),
        ]

        result = detector.predict(frame)
        left = next(d for d in result.detections if d.class_name == 'person' and d.box.x1 == 100)
        right = next(d for d in result.detections if d.class_name == 'person' and d.box.x1 == 400)
        self.assertEqual(result.tracked_workers, 2)
        self.assertNotEqual(left.track_id, right.track_id)

        gloves = next(d for d in result.violations if d.class_name == 'NO-Gloves')
        mask = next(d for d in result.violations if d.class_name == 'NO-Mask')
        self.assertEqual(gloves.track_id, left.track_id)
        self.assertEqual(mask.track_id, right.track_id)

        events = {event.track_id: event.violation_type for event in result.events}
        self.assertEqual(events, {left.track_id: 'NO-Gloves', right.track_id: 'NO-Mask'})

    def test_tracking_can_be_disabled(self) -> None:
        detector = PPEDetector(DetectionConfig(spatial_filter=False), TrackingConfig(enabled=False))
        frame = np.zeros((480, 640, 3), dtype=np.uint8)
        detector._infer_all = lambda _frame: [  # type: ignore[method-assign]
            ('person', [('person', 0.9, BoundingBox(10, 10, 100, 200))]),
        ]
        result = detector.predict(frame)
        self.assertEqual(result.tracked_workers, 0)
        self.assertEqual(result.events, ())
        self.assertIsNone(result.detections[0].track_id)


if __name__ == '__main__':
    unittest.main()
