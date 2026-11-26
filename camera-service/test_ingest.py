"""Tests for the Laravel event publisher (no camera or network needed)."""

import json
import unittest
from unittest.mock import MagicMock, patch
from urllib.error import URLError

from config import IngestConfig
from ingest import EventPublisher


def event(event_id: int, timestamp: str = '2026-11-26T10:00:00Z') -> MagicMock:
    record = MagicMock()
    record.as_dict.return_value = {
        'event_id': event_id,
        'worker_id': 'worker-001',
        'track_id': 1,
        'violation_type': 'NO-Mask',
        'timestamp': timestamp,
        'confidence': 0.87,
        'frames_confirmed': 2,
        'box': {'x1': 1, 'y1': 2, 'x2': 3, 'y2': 4},
    }
    return record


class DetectorStub:
    def __init__(self, events):
        self.events = tuple(events)


class IngestConfigTests(unittest.TestCase):
    def test_rejects_invalid_settings(self):
        with self.assertRaises(ValueError):
            IngestConfig(url='localhost:8001')
        with self.assertRaises(ValueError):
            IngestConfig(batch_size=0)

    def test_environment_overrides(self):
        with patch.dict(
            'os.environ',
            {
                'LARAVEL_INGEST_ENABLED': 'true',
                'LARAVEL_INGEST_URL': 'http://laravel.test/api/ingest',
                'LARAVEL_INGEST_API_KEY': 'secret',
                'LARAVEL_CAMERA_NAME': 'cam-a',
            },
        ):
            config = IngestConfig.from_env()
        self.assertTrue(config.enabled)
        self.assertEqual(config.url, 'http://laravel.test/api/ingest')
        self.assertEqual(config.api_key, 'secret')
        self.assertEqual(config.camera_name, 'cam-a')


class EventPublisherTests(unittest.TestCase):
    def setUp(self):
        self.config = IngestConfig(
            enabled=True,
            url='http://127.0.0.1:8001/api/v1/ingest/violation-events',
            api_key='test-key',
            batch_size=2,
        )

    def test_collect_queues_each_event_once(self):
        events = (event(1), event(2), event(1))
        publisher = EventPublisher(self.config, DetectorStub(events))

        self.assertEqual(publisher.collect(), 2)
        self.assertEqual(publisher.status().pending, 2)
        self.assertEqual(publisher.collect(), 0)

    def test_collect_distinguishes_reused_ids_from_new_sessions(self):
        events = (event(1, '2026-11-26T10:00:00Z'), event(1, '2026-11-26T11:00:00Z'))
        publisher = EventPublisher(self.config, DetectorStub(events))
        self.assertEqual(publisher.collect(), 2)

    def test_flush_posts_batch_and_api_key(self):
        publisher = EventPublisher(self.config, DetectorStub((event(1),)))
        publisher.collect()

        response = MagicMock()
        response.__enter__.return_value.status = 200
        response.__enter__.return_value.read.return_value = b'{}'
        with patch('ingest.urlopen', return_value=response) as urlopen:
            self.assertEqual(publisher.flush(), 1)

        request = urlopen.call_args.args[0]
        self.assertEqual(request.get_header('X-ingest-key'), 'test-key')
        payload = json.loads(request.data)
        self.assertEqual(payload['session']['name'], 'kitchen-camera-01')
        self.assertEqual(payload['events'][0]['violation_type'], 'NO-Mask')
        self.assertEqual(publisher.status().pending, 0)
        self.assertEqual(publisher.status().sent, 1)

    def test_flush_requeues_batch_on_network_failure(self):
        publisher = EventPublisher(self.config, DetectorStub((event(1),)))
        publisher.collect()

        with patch('ingest.urlopen', side_effect=URLError('offline')):
            self.assertEqual(publisher.flush(), 0)

        status = publisher.status()
        self.assertEqual(status.pending, 1)
        self.assertEqual(status.failed, 1)
        self.assertIn('offline', status.last_error)

    def test_flush_sends_only_one_batch_at_a_time(self):
        publisher = EventPublisher(self.config, DetectorStub((event(1), event(2), event(3))))
        publisher.collect()
        self.assertEqual(publisher.status().pending, 3)

        with patch('ingest.urlopen') as urlopen:
            response = urlopen.return_value.__enter__.return_value
            response.status = 200
            response.read.return_value = b'{}'
            self.assertEqual(publisher.flush(), 2)

        self.assertEqual(publisher.status().pending, 1)


if __name__ == '__main__':
    unittest.main()
