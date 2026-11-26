<?php

namespace Tests\Feature;

use App\Models\ViolationEvent;
use Illuminate\Foundation\Testing\RefreshDatabase;
use Illuminate\Support\Facades\Http;
use Illuminate\Support\Facades\Storage;
use Tests\TestCase;

class SyncCameraEventsCommandTest extends TestCase
{
    use RefreshDatabase;

    public function test_command_stores_polled_events_and_deduplicates_them(): void
    {
        Storage::fake('local');
        Http::fake([
            (string) config('camera.events_url') => Http::response([
                'count' => 1,
                'events' => [$this->event()],
            ]),
            (string) config('camera.snapshot_url') => Http::response(
                '\xFF\xD8\xFF\xD9',
                200,
                ['Content-Type' => 'image/jpeg'],
            ),
        ]);

        $this->artisan('camera:sync-events')
            ->expectsOutputToContain('Fetched 1 event(s): 1 stored, 0 already known.')
            ->assertSuccessful();

        $this->assertDatabaseCount('violation_events', 1);
        $this->assertDatabaseHas('violation_events', [
            'source' => ViolationEvent::SOURCE_POLLING,
            'temporary_worker_id' => 'worker-001',
        ]);

        $this->artisan('camera:sync-events')
            ->expectsOutputToContain('Fetched 1 event(s): 0 stored, 1 already known.')
            ->assertSuccessful();

        $this->assertDatabaseCount('violation_events', 1);
    }

    public function test_command_succeeds_when_the_camera_service_is_unavailable(): void
    {
        Http::fake([
            (string) config('camera.events_url') => Http::response('', 503),
        ]);

        $this->artisan('camera:sync-events')
            ->expectsOutputToContain('Fetched 0 event(s): 0 stored, 0 already known.')
            ->assertSuccessful();

        $this->assertDatabaseCount('violation_events', 0);
    }

    /**
     * @return array<string, mixed>
     */
    private function event(): array
    {
        return [
            'event_id' => 9,
            'worker_id' => 'worker-001',
            'track_id' => 4,
            'violation_type' => 'NO-Gloves',
            'timestamp' => '2026-11-26T13:05:00+00:00',
            'confidence' => 0.76,
            'frames_confirmed' => 2,
            'box' => ['x1' => 10, 'y1' => 20, 'x2' => 110, 'y2' => 220],
        ];
    }
}
