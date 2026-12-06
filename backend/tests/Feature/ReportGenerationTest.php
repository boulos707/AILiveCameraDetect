<?php

namespace Tests\Feature;

use App\Models\CameraSession;
use App\Models\Report;
use App\Models\User;
use App\Models\ViolationEvent;
use App\Services\ReportService;
use Illuminate\Foundation\Testing\RefreshDatabase;
use Illuminate\Support\Carbon;
use Illuminate\Support\Facades\Storage;
use Laravel\Sanctum\Sanctum;
use Tests\TestCase;

class ReportGenerationTest extends TestCase
{
    use RefreshDatabase;

    public function test_report_generation_calculates_metrics_and_dedupes_event_keys(): void
    {
        Storage::fake('local');
        config()->set('camera.report_disk', 'local');
        config()->set('camera.report_directory', 'reports');

        $session = CameraSession::factory()->create();
        $start = Carbon::parse('2026-12-06 10:00:00');
        $end = Carbon::parse('2026-12-06 12:00:00');

        // worker-001: missing mask + gloves (2 events)
        $this->createEvent($session, 'evt-1', 'worker-001', ViolationEvent::TYPE_NO_MASK, $start->copy()->addMinutes(5));
        $this->createEvent($session, 'evt-2', 'worker-001', ViolationEvent::TYPE_NO_GLOVES, $start->copy()->addMinutes(6));
        // worker-002: missing hairnet
        $this->createEvent($session, 'evt-3', 'worker-002', ViolationEvent::TYPE_NO_HAIRNET, $start->copy()->addMinutes(10));
        // duplicate event_key should not inflate counts (DB unique constraint rejects it, as ingestion does)
        try {
            $this->createEvent($session, 'evt-3', 'worker-002', ViolationEvent::TYPE_NO_HAIRNET, $start->copy()->addMinutes(10));
        } catch (\Illuminate\Database\QueryException) {
            // expected: duplicate frame/event must not create a second row
        }
        // outside window
        $this->createEvent($session, 'evt-old', 'worker-003', ViolationEvent::TYPE_NO_MASK, $start->copy()->subMinute());

        $report = app(ReportService::class)->generate($end, 2);

        $this->assertInstanceOf(Report::class, $report);
        $this->assertSame(2, $report->unique_workers_detected);
        $this->assertSame(2, $report->unique_workers_with_violations);
        $this->assertSame(3, $report->total_violation_events);
        $this->assertSame(1, $report->missing_gloves_count);
        $this->assertSame(1, $report->missing_masks_count);
        $this->assertSame(1, $report->missing_hairnets_count);
        $this->assertSame(50.0, (float) $report->gloves_compliance_percent);
        $this->assertSame(50.0, (float) $report->masks_compliance_percent);
        $this->assertSame(50.0, (float) $report->hairnets_compliance_percent);
        $this->assertSame(50.0, (float) $report->overall_compliance_percent);
        $this->assertNotNull($report->pdf_path);
        Storage::disk('local')->assertExists($report->pdf_path);
    }

    public function test_report_api_lists_and_downloads_reports(): void
    {
        Storage::fake('local');
        config()->set('camera.report_disk', 'local');
        Sanctum::actingAs(User::factory()->create());

        $report = Report::query()->create([
            'name' => 'Safety Report Test',
            'report_type' => Report::TYPE_SCHEDULED,
            'period_start' => now()->subHours(2),
            'period_end' => now(),
            'unique_workers_detected' => 2,
            'unique_workers_with_violations' => 1,
            'total_violation_events' => 3,
            'missing_gloves_count' => 1,
            'missing_masks_count' => 1,
            'missing_hairnets_count' => 1,
            'gloves_compliance_percent' => 50,
            'masks_compliance_percent' => 50,
            'hairnets_compliance_percent' => 50,
            'overall_compliance_percent' => 50,
            'pdf_path' => 'reports/test.pdf',
            'summary' => ['event_keys_counted' => 3],
        ]);
        Storage::disk('local')->put('reports/test.pdf', '%PDF-test');

        $this->getJson('/api/v1/reports')
            ->assertOk()
            ->assertJsonPath('data.0.id', $report->id)
            ->assertJsonPath('data.0.total_violation_events', 3);

        $this->getJson('/api/v1/reports/'.$report->id)
            ->assertOk()
            ->assertJsonPath('data.name', 'Safety Report Test');

        $response = $this->get('/api/v1/reports/'.$report->id.'/download');
        $response->assertOk();
        $this->assertStringContainsString('application/pdf', (string) $response->headers->get('content-type'));
    }

    public function test_generate_report_command_creates_report(): void
    {
        Storage::fake('local');
        config()->set('camera.report_disk', 'local');

        $this->artisan('reports:generate --hours=2 --at="2026-12-06 12:00:00"')
            ->assertExitCode(0);

        $this->assertDatabaseCount('reports', 1);
        $report = Report::query()->firstOrFail();
        $this->assertSame('2026-12-06 10:00:00', $report->period_start?->format('Y-m-d H:i:s'));
    }

    private function createEvent(CameraSession $session, string $key, string $workerId, string $type, Carbon $occurredAt): ViolationEvent
    {
        return ViolationEvent::query()->create([
            'camera_session_id' => $session->id,
            'event_key' => $key,
            'source_event_id' => $key,
            'source' => ViolationEvent::SOURCE_WEBHOOK,
            'temporary_worker_id' => $workerId,
            'track_id' => 1,
            'violation_type' => $type,
            'confidence' => 0.9,
            'frames_confirmed' => 3,
            'bounding_box' => ['x1' => 1, 'y1' => 1, 'x2' => 2, 'y2' => 2],
            'occurred_at' => $occurredAt,
            'received_at' => $occurredAt,
        ]);
    }
}
