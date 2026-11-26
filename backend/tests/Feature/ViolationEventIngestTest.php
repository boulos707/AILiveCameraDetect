<?php

namespace Tests\Feature;

use App\Models\ViolationEvent;
use Illuminate\Foundation\Testing\RefreshDatabase;
use Illuminate\Support\Facades\Http;
use Illuminate\Support\Facades\Storage;
use Tests\TestCase;

class ViolationEventIngestTest extends TestCase
{
    use RefreshDatabase;

    protected function setUp(): void
    {
        parent::setUp();

        config()->set('ingest.api_key', 'test-ingest-key');
    }

    public function test_ingest_rejects_requests_without_a_valid_api_key(): void
    {
        Http::fake();

        $this->postJson('/api/v1/ingest/violation-events', $this->payload())
            ->assertUnauthorized();

        $this->withHeaders(['X-Ingest-Key' => 'wrong-key'])
            ->postJson('/api/v1/ingest/violation-events', $this->payload())
            ->assertUnauthorized();

        $this->assertDatabaseCount('violation_events', 0);
    }

    public function test_ingest_stores_session_event_and_snapshot(): void
    {
        Storage::fake('local');
        Http::fake([
            (string) config('camera.snapshot_url') => Http::response(
                '\xFF\xD8\xFF\xD9',
                200,
                ['Content-Type' => 'image/jpeg'],
            ),
        ]);

        $this->withHeaders(['X-Ingest-Key' => 'test-ingest-key'])
            ->postJson('/api/v1/ingest/violation-events', $this->payload([$this->event()]))
            ->assertCreated()
            ->assertJson([
                'message' => 'Violation events accepted.',
                'created' => 1,
                'duplicates' => 0,
                'received' => 1,
            ]);

        $this->assertDatabaseHas('camera_sessions', [
            'reference' => 'kitchen-camera-01',
            'name' => 'Kitchen Camera 01',
            'location' => 'Main kitchen',
        ]);

        $event = ViolationEvent::query()->firstOrFail();

        $this->assertSame('worker-001', $event->temporary_worker_id);
        $this->assertSame('NO-Mask', $event->violation_type);
        $this->assertSame('webhook', $event->source);
        $this->assertSame(0.87, (float) $event->confidence);
        $this->assertSame(['x1' => 120, 'y1' => 110, 'x2' => 180, 'y2' => 170], $event->bounding_box);
        $this->assertSame('evidence/'.$event->event_key.'.jpg', $event->evidence_path);
        Storage::disk('local')->assertExists($event->evidence_path);
    }

    public function test_ingest_deduplicates_the_same_event_on_retry(): void
    {
        Http::fake([
            (string) config('camera.snapshot_url') => Http::response('', 503),
        ]);

        $payload = $this->payload([$this->event()]);

        $this->withHeaders(['X-Ingest-Key' => 'test-ingest-key'])
            ->postJson('/api/v1/ingest/violation-events', $payload)
            ->assertCreated()
            ->assertJson(['created' => 1, 'duplicates' => 0]);

        $this->withHeaders(['X-Ingest-Key' => 'test-ingest-key'])
            ->postJson('/api/v1/ingest/violation-events', $payload)
            ->assertCreated()
            ->assertJson(['created' => 0, 'duplicates' => 1]);

        $this->assertDatabaseCount('violation_events', 1);
    }

    public function test_ingest_rejects_an_invalid_event(): void
    {
        Http::fake();

        $this->withHeaders(['X-Ingest-Key' => 'test-ingest-key'])
            ->postJson('/api/v1/ingest/violation-events', $this->payload([
                $this->event(['violation_type' => 'NO-Helmet']),
            ]))
            ->assertUnprocessable()
            ->assertJsonValidationErrors('events.0.violation_type');

        $this->assertDatabaseCount('violation_events', 0);
    }

    public function test_ingest_keeps_a_supplied_evidence_path(): void
    {
        Http::fake();

        $this->withHeaders(['X-Ingest-Key' => 'test-ingest-key'])
            ->postJson('/api/v1/ingest/violation-events', $this->payload([
                $this->event(['evidence_path' => 'evidence/manual-review.jpg']),
            ]))
            ->assertCreated();

        $this->assertDatabaseHas('violation_events', [
            'evidence_path' => 'evidence/manual-review.jpg',
        ]);
    }

    /**
     * @param  array<int, array<string, mixed>>  $events
     * @param  array<string, mixed>  $session
     * @return array<string, mixed>
     */
    private function payload(array $events = [], array $session = []): array
    {
        return [
            'session' => array_merge([
                'reference' => 'kitchen-camera-01',
                'name' => 'Kitchen Camera 01',
                'location' => 'Main kitchen',
            ], $session),
            'events' => $events === [] ? [$this->event()] : $events,
        ];
    }

    /**
     * @param  array<string, mixed>  $overrides
     * @return array<string, mixed>
     */
    private function event(array $overrides = []): array
    {
        return array_merge([
            'event_id' => 1,
            'worker_id' => 'worker-001',
            'track_id' => 3,
            'violation_type' => 'NO-Mask',
            'timestamp' => '2026-11-26T12:34:56+00:00',
            'confidence' => 0.87,
            'frames_confirmed' => 2,
            'box' => ['x1' => 120, 'y1' => 110, 'x2' => 180, 'y2' => 170],
        ], $overrides);
    }
}
