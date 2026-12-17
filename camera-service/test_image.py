"""Unit tests for the uploaded-image PPE check (no camera, weights, or network)."""

import unittest
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError, URLError

import cv2
import numpy as np

import auth
from app import _status_code_for
from auth import bearer_token, verify_dashboard_token
from config import DetectionConfig, IngestConfig, TrackingConfig
from detector import BoundingBox, PPEDetector
from errors import (
    AuthenticationError,
    AuthenticationUnavailableError,
    DetectionError,
    InvalidImageError,
)
from image import (
    MAX_IMAGE_DIMENSION,
    MAX_UPLOAD_BYTES,
    annotated_image_data_url,
    decode_uploaded_image,
)


def encoded_frame(extension: str, width: int = 64, height: int = 48) -> bytes:
    frame = np.zeros((height, width, 3), dtype=np.uint8)
    success, buffer = cv2.imencode(extension, frame)
    if not success:
        raise AssertionError(f'Could not create test {extension} image')
    return buffer.tobytes()


class ImageValidationTests(unittest.TestCase):
    def test_decodes_jpeg_and_png_by_content(self) -> None:
        for extension in ('.jpg', '.png'):
            with self.subTest(extension=extension):
                frame = decode_uploaded_image(encoded_frame(extension))
                self.assertEqual(frame.shape[:2], (48, 64))

    def test_rejects_empty_and_non_image_bytes(self) -> None:
        with self.assertRaises(InvalidImageError):
            decode_uploaded_image(b'')
        with self.assertRaises(InvalidImageError):
            decode_uploaded_image(b'not an image at all')

    def test_rejects_renamed_non_image_file(self) -> None:
        renamed = b'GIF89a' + b'0' * 100
        with self.assertRaises(InvalidImageError):
            decode_uploaded_image(renamed)

    def test_rejects_corrupt_image_signature(self) -> None:
        corrupt = encoded_frame('.jpg')[:40]
        with self.assertRaises(InvalidImageError):
            decode_uploaded_image(corrupt)

    def test_rejects_file_larger_than_10_mb(self) -> None:
        oversized = b'\xff\xd8\xff' + b'0' * MAX_UPLOAD_BYTES
        with self.assertRaisesRegex(InvalidImageError, '10 MB'):
            decode_uploaded_image(oversized)

    def test_rejects_image_larger_than_4096_px(self) -> None:
        oversized = encoded_frame('.png', width=MAX_IMAGE_DIMENSION + 1, height=8)
        with self.assertRaisesRegex(InvalidImageError, '4096 px'):
            decode_uploaded_image(oversized)

    def test_annotated_image_is_a_jpeg_data_url(self) -> None:
        frame = np.zeros((24, 32, 3), dtype=np.uint8)
        data_url = annotated_image_data_url(frame)
        self.assertTrue(data_url.startswith('data:image/jpeg;base64,'))


class ImageErrorResponseTests(unittest.TestCase):
    def test_errors_map_to_expected_status_codes(self) -> None:
        self.assertEqual(_status_code_for(InvalidImageError('bad')), 400)
        self.assertEqual(_status_code_for(AuthenticationError('sign in')), 401)
        self.assertEqual(
            _status_code_for(AuthenticationUnavailableError('offline')), 503
        )
        self.assertEqual(_status_code_for(DetectionError('disabled')), 503)


class DashboardAuthenticationTests(unittest.TestCase):
    def test_requires_bearer_token(self) -> None:
        with self.assertRaises(AuthenticationError):
            bearer_token(None)
        with self.assertRaises(AuthenticationError):
            bearer_token('Basic abc')
        self.assertEqual(bearer_token('Bearer  token-1  '), 'token-1')

    def test_auth_check_url_uses_laravel_api(self) -> None:
        config = IngestConfig(url='http://127.0.0.1:8001/api/v1/ingest/violation-events')
        self.assertEqual(config.auth_check_url, 'http://127.0.0.1:8001/api/v1/auth/me')

    def test_accepts_token_when_laravel_approves(self) -> None:
        response = MagicMock()
        response.__enter__.return_value.status = 200
        with patch.object(auth, 'urlopen', return_value=response) as urlopen:
            verify_dashboard_token('token-1', 'http://laravel.test/api/v1/auth/me', 5.0)

        request = urlopen.call_args.args[0]
        self.assertEqual(request.get_header('Authorization'), 'Bearer token-1')

    def test_rejects_expired_token(self) -> None:
        error = HTTPError('http://laravel.test', 401, 'Unauthorized', {}, None)
        with patch.object(auth, 'urlopen', side_effect=error):
            with self.assertRaises(AuthenticationError):
                verify_dashboard_token('bad', 'http://laravel.test/api/v1/auth/me', 5.0)

    def test_handles_laravel_outage(self) -> None:
        with patch.object(auth, 'urlopen', side_effect=URLError('offline')):
            with self.assertRaises(AuthenticationUnavailableError):
                verify_dashboard_token('token-1', 'http://laravel.test/api/v1/auth/me', 5.0)


class ImageTrackingIsolationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.detector = PPEDetector(
            DetectionConfig(spatial_filter=False),
            TrackingConfig(min_hits=1, confirm_frames=1, reemit_cooldown_seconds=0),
        )
        self.frame = np.zeros((480, 640, 3), dtype=np.uint8)
        self.detector._infer_all = lambda _frame: [  # type: ignore[method-assign]
            ('person', [('person', 0.9, BoundingBox(100, 100, 200, 400))]),
            ('hairnet_gloves', [('bare_hand', 0.8, BoundingBox(110, 300, 150, 380))]),
            ('kitchen_mask', [('no_mask', 0.7, BoundingBox(120, 110, 180, 170))]),
            ('construction_ppe', []),
        ]

    def test_image_check_does_not_touch_live_tracking_or_events(self) -> None:
        byte_track = self.detector._byte_track
        violation_tracker = self.detector._violation_tracker
        def track_state():
            return [
                (track.track_id, track.hits, track.age, track.last_frame, track.lost)
                for track in byte_track._tracks
            ]

        before_tracks = track_state()
        before_next_id = byte_track._next_id
        before_frame_id = byte_track.frame_id

        result = self.detector.predict(self.frame, track=False)

        self.assertEqual(result.events, ())
        self.assertEqual(result.tracked_workers, 0)
        self.assertTrue(all(item.track_id is None for item in result.violations))
        self.assertEqual(len(result.violations), 2)
        self.assertEqual(violation_tracker.events, ())
        self.assertEqual(byte_track._next_id, before_next_id)
        self.assertEqual(byte_track.frame_id, before_frame_id)
        self.assertEqual(track_state(), before_tracks)

        # The live path still starts at worker-001 and can confirm events.
        live = self.detector.predict(self.frame)
        self.assertEqual(live.tracked_workers, 1)
        self.assertEqual({event.worker_id for event in live.events}, {'worker-001'})
        self.assertEqual(len(violation_tracker.events), 2)


if __name__ == '__main__':
    unittest.main()
