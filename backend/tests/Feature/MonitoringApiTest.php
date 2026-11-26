<?php

namespace Tests\Feature;

use App\Models\CameraSession;
use App\Models\User;
use App\Models\ViolationEvent;
use Illuminate\Foundation\Testing\RefreshDatabase;
use Illuminate\Support\Facades\Hash;
use Illuminate\Support\Facades\Storage;
use Laravel\Sanctum\Sanctum;
use Tests\TestCase;

class MonitoringApiTest extends TestCase
{
    use RefreshDatabase;

    public function test_monitoring_endpoints_require_authentication(): void
    {
        $this->getJson('/api/v1/monitoring/statistics')->assertUnauthorized();
        $this->getJson('/api/v1/violations')->assertUnauthorized();
    }

    public function test_user_can_login_and_use_the_bearer_token(): void
    {
        $user = User::factory()->create([
            'email' => 'manager@example.com',
            'password' => Hash::make('password123'),
        ]);

        $response = $this->postJson('/api/v1/auth/login', [
            'email' => 'manager@example.com',
            'password' => 'password123',
        ])
            ->assertOk()
            ->assertJsonStructure(['token', 'user' => ['id', 'name', 'email']]);

        $this->withToken($response->json('token'))
            ->getJson('/api/v1/auth/me')
            ->assertOk()
            ->assertJsonPath('user.id', $user->id);

        $this->withToken($response->json('token'))
            ->postJson('/api/v1/auth/logout')
            ->assertOk();
    }

    public function test_login_rejects_incorrect_credentials(): void
    {
        User::factory()->create([
            'email' => 'manager@example.com',
            'password' => Hash::make('password123'),
        ]);

        $this->postJson('/api/v1/auth/login', [
            'email' => 'manager@example.com',
            'password' => 'wrong-password',
        ])
            ->assertUnprocessable()
            ->assertJsonValidationErrors('email');
    }

    public function test_statistics_summarize_stored_events(): void
    {
        Sanctum::actingAs(User::factory()->create());

        $this->createEvent(ViolationEvent::TYPE_NO_MASK, now()->toDateTimeString(), 'worker-001');
        $this->createEvent(ViolationEvent::TYPE_NO_GLOVES, now()->subDay()->toDateTimeString(), 'worker-002');

        $this->getJson('/api/v1/monitoring/statistics')
            ->assertOk()
            ->assertJsonStructure([
                'total_events',
                'events_today',
                'unique_workers',
                'average_confidence',
                'last_event_at',
                'by_type',
                'by_day',
                'active_camera_sessions',
                'latest_events',
            ])
            ->assertJsonPath('total_events', 2)
            ->assertJsonPath('events_today', 1)
            ->assertJsonPath('unique_workers', 2)
            ->assertJsonPath('by_type.NO-Mask', 1)
            ->assertJsonPath('by_type.NO-Gloves', 1);
    }

    public function test_history_can_be_filtered_by_type_and_date(): void
    {
        Sanctum::actingAs(User::factory()->create());

        $todayEvent = $this->createEvent(
            ViolationEvent::TYPE_NO_MASK,
            now()->toDateTimeString(),
            'worker-001',
        );
        $this->createEvent(
            ViolationEvent::TYPE_NO_GLOVES,
            now()->subDays(3)->toDateTimeString(),
            'worker-002',
        );

        $this->getJson('/api/v1/violations?violation_type=NO-Mask')
            ->assertOk()
            ->assertJsonCount(1, 'data')
            ->assertJsonPath('data.0.id', $todayEvent->id)
            ->assertJsonPath('total', 1);

        $this->getJson('/api/v1/violations?from='.now()->subDay()->format('Y-m-d'))
            ->assertOk()
            ->assertJsonCount(1, 'data');
    }

    public function test_violation_detail_includes_camera_metadata(): void
    {
        Sanctum::actingAs(User::factory()->create());

        $event = $this->createEvent(
            ViolationEvent::TYPE_NO_HAIRNET,
            now()->toDateTimeString(),
            'worker-003',
        );

        $this->getJson('/api/v1/violations/'.$event->id)
            ->assertOk()
            ->assertJsonPath('data.id', $event->id)
            ->assertJsonPath('data.temporary_worker_id', 'worker-003')
            ->assertJsonPath('data.camera_name', $event->cameraSession->name);
    }

    public function test_evidence_endpoint_returns_the_stored_snapshot(): void
    {
        Storage::fake('local');
        Sanctum::actingAs(User::factory()->create());

        $event = $this->createEvent(ViolationEvent::TYPE_NO_MASK, now()->toDateTimeString());
        $event->forceFill([
            'evidence_path' => 'evidence/'.$event->event_key.'.jpg',
        ])->save();

        Storage::disk('local')->put($event->evidence_path, 'jpeg-bytes');

        $this->getJson('/api/v1/violations/'.$event->id.'/evidence')
            ->assertOk()
            ->assertHeader('Content-Type', 'image/jpeg')
            ->assertContent('jpeg-bytes');
    }

    private function createEvent(
        string $violationType,
        string $occurredAt,
        string $workerId = 'worker-001',
    ): ViolationEvent {
        return ViolationEvent::factory()->create([
            'camera_session_id' => CameraSession::factory(),
            'violation_type' => $violationType,
            'occurred_at' => $occurredAt,
            'temporary_worker_id' => $workerId,
            'confidence' => 0.8,
        ]);
    }
}
