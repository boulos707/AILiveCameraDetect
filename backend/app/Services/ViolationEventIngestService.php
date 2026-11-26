<?php

namespace App\Services;

use App\Models\CameraSession;
use App\Models\ViolationEvent;
use Illuminate\Database\UniqueConstraintViolationException;
use Illuminate\Support\Carbon;
use Illuminate\Support\Facades\Log;
use InvalidArgumentException;
use Throwable;

class ViolationEventIngestService
{
    public function __construct(private readonly EvidenceSnapshotService $evidenceSnapshots) {}

    /**
     * Persist a batch of violation events, ignoring events already stored.
     *
     * @param  array<string, mixed>  $payload
     * @return array{created: int, duplicates: int, received: int}
     */
    public function ingest(array $payload, string $source = ViolationEvent::SOURCE_WEBHOOK): array
    {
        $session = $this->resolveSession(is_array($payload['session'] ?? null) ? $payload['session'] : []);
        $events = is_array($payload['events'] ?? null) ? $payload['events'] : [];
        $receivedAt = now();
        $created = 0;
        $duplicates = 0;

        foreach ($events as $event) {
            if (! is_array($event)) {
                continue;
            }

            try {
                $attributes = $this->normalizeEvent($event, $session, $source, $receivedAt);
                $storedEvent = ViolationEvent::create($attributes);
            } catch (UniqueConstraintViolationException) {
                $duplicates++;

                continue;
            } catch (Throwable $exception) {
                Log::warning('Skipping malformed violation event: '.$exception->getMessage());

                continue;
            }

            $created++;

            if ($attributes['evidence_path'] === null) {
                $this->evidenceSnapshots->capture($storedEvent);
            }
        }

        return [
            'created' => $created,
            'duplicates' => $duplicates,
            'received' => count($events),
        ];
    }

    /**
     * @param  array<string, mixed>  $session
     */
    private function resolveSession(array $session): CameraSession
    {
        $reference = trim((string) ($session['reference'] ?? config('camera.session_reference')));
        $name = trim((string) ($session['name'] ?? config('camera.session_name')));
        $location = $session['location'] ?? config('camera.session_location');

        $reference = $reference !== '' ? $reference : (string) config('camera.session_reference');
        $name = $name !== '' ? $name : (string) config('camera.session_name');
        $location = is_string($location) && trim($location) !== '' ? trim($location) : null;

        $cameraSession = CameraSession::updateOrCreate(
            ['reference' => $reference],
            ['name' => $name, 'location' => $location],
        );

        if ($cameraSession->started_at === null) {
            $cameraSession->forceFill(['started_at' => now()])->save();
        }

        return $cameraSession;
    }

    /**
     * @param  array<string, mixed>  $event
     * @return array<string, mixed>
     */
    private function normalizeEvent(
        array $event,
        CameraSession $session,
        string $source,
        Carbon $receivedAt,
    ): array {
        $timestamp = trim((string) ($event['timestamp'] ?? ''));
        $workerId = trim((string) ($event['worker_id'] ?? ''));
        $violationType = trim((string) ($event['violation_type'] ?? ''));

        if ($timestamp === '' || $workerId === '' || $violationType === '') {
            throw new InvalidArgumentException('Event is missing required fields.');
        }

        $occurredAt = Carbon::parse($timestamp);
        $boundingBox = $this->normalizeBoundingBox($event['box'] ?? null);
        $confidence = round((float) ($event['confidence'] ?? 0), 4);

        $identity = [
            'event_id' => (string) ($event['event_id'] ?? ''),
            'worker_id' => $workerId,
            'track_id' => isset($event['track_id']) ? (int) $event['track_id'] : null,
            'violation_type' => $violationType,
            'timestamp' => $occurredAt->toIso8601String(),
            'confidence' => $confidence,
            'bounding_box' => $boundingBox,
        ];
        $eventKey = hash('sha256', json_encode($identity, JSON_THROW_ON_ERROR));

        return [
            'camera_session_id' => $session->id,
            'event_key' => $eventKey,
            'source_event_id' => (string) ($event['event_id'] ?? ''),
            'source' => $source,
            'temporary_worker_id' => $workerId,
            'track_id' => isset($event['track_id']) ? (int) $event['track_id'] : null,
            'violation_type' => $violationType,
            'confidence' => $confidence,
            'frames_confirmed' => max(1, (int) ($event['frames_confirmed'] ?? 1)),
            'bounding_box' => $boundingBox,
            'occurred_at' => $occurredAt->toDateTimeString(),
            'received_at' => $receivedAt->toDateTimeString(),
            'evidence_path' => $this->sanitizeEvidencePath($event['evidence_path'] ?? null),
        ];
    }

    /**
     * @return array<string, int>|null
     */
    private function normalizeBoundingBox(mixed $box): ?array
    {
        if (! is_array($box)) {
            return null;
        }

        return [
            'x1' => (int) ($box['x1'] ?? 0),
            'y1' => (int) ($box['y1'] ?? 0),
            'x2' => (int) ($box['x2'] ?? 0),
            'y2' => (int) ($box['y2'] ?? 0),
        ];
    }

    private function sanitizeEvidencePath(mixed $path): ?string
    {
        if (! is_string($path)) {
            return null;
        }

        $path = trim($path);

        if ($path === '' || preg_match('/^(?:https?:\/\/|evidence\/)/', $path) !== 1) {
            return null;
        }

        return $path;
    }
}
