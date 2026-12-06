<?php

namespace App\Services;

use App\Models\Report;
use App\Models\ViolationEvent;
use Barryvdh\DomPDF\Facade\Pdf;
use Illuminate\Support\Carbon;
use Illuminate\Support\Collection;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Storage;

class ReportService
{
    /**
     * Generate a safety report for a fixed period.
     *
     * Violation events are stored once per confirmed violation episode
     * (unique event_key) so repeated video frames do not inflate counts.
     */
    public function generate(Carbon $periodEnd, int $hours = 2, string $reportType = Report::TYPE_SCHEDULED): Report
    {
        $periodEnd = $periodEnd->copy()->seconds(0);
        $periodStart = $periodEnd->copy()->subHours($hours);

        $existing = Report::query()
            ->where('report_type', $reportType)
            ->where('period_start', $periodStart)
            ->where('period_end', $periodEnd)
            ->first();

        if ($existing !== null) {
            return $existing;
        }

        $events = ViolationEvent::query()
            ->select(['id', 'event_key', 'temporary_worker_id', 'violation_type', 'confidence', 'occurred_at'])
            ->where('occurred_at', '>=', $periodStart)
            ->where('occurred_at', '<', $periodEnd)
            ->orderBy('occurred_at')
            ->get();

        $metrics = $this->calculateMetrics($events);

        $name = sprintf(
            'Safety Report %s - %s',
            $periodStart->format('Y-m-d H:i'),
            $periodEnd->format('H:i'),
        );

        $report = DB::transaction(function () use (
            $name,
            $reportType,
            $periodStart,
            $periodEnd,
            $metrics,
            $events,
        ): Report {
            $report = Report::query()->create([
                'name' => $name,
                'report_type' => $reportType,
                'period_start' => $periodStart,
                'period_end' => $periodEnd,
                'unique_workers_detected' => $metrics['unique_workers_detected'],
                'unique_workers_with_violations' => $metrics['unique_workers_with_violations'],
                'total_violation_events' => $metrics['total_violation_events'],
                'missing_gloves_count' => $metrics['missing_gloves_count'],
                'missing_masks_count' => $metrics['missing_masks_count'],
                'missing_hairnets_count' => $metrics['missing_hairnets_count'],
                'gloves_compliance_percent' => $metrics['gloves_compliance_percent'],
                'masks_compliance_percent' => $metrics['masks_compliance_percent'],
                'hairnets_compliance_percent' => $metrics['hairnets_compliance_percent'],
                'overall_compliance_percent' => $metrics['overall_compliance_percent'],
                'summary' => [
                    'period_hours' => (int) $periodStart->diffInHours($periodEnd),
                    'workers_without_violations' => max(
                        0,
                        $metrics['unique_workers_detected'] - $metrics['unique_workers_with_violations']
                    ),
                    'average_confidence' => $metrics['average_confidence'],
                    'violation_types' => [
                        ViolationEvent::TYPE_NO_GLOVES => $metrics['missing_gloves_count'],
                        ViolationEvent::TYPE_NO_MASK => $metrics['missing_masks_count'],
                        ViolationEvent::TYPE_NO_HAIRNET => $metrics['missing_hairnets_count'],
                    ],
                    'event_keys_counted' => $events->pluck('event_key')->unique()->count(),
                ],
            ]);

            $pdfPath = $this->renderPdf($report);
            $report->forceFill(['pdf_path' => $pdfPath])->save();

            return $report;
        });

        return $report->fresh() ?? $report;
    }

    /**
     * @param  Collection<int, ViolationEvent>  $events
     * @return array<string, int|float|null>
     */
    public function calculateMetrics(Collection $events): array
    {
        $uniqueEvents = $events->unique('event_key')->values();
        $workerIds = $uniqueEvents->pluck('temporary_worker_id')->filter()->unique();

        $glovesWorkers = $uniqueEvents
            ->where('violation_type', ViolationEvent::TYPE_NO_GLOVES)
            ->pluck('temporary_worker_id')
            ->unique();
        $maskWorkers = $uniqueEvents
            ->where('violation_type', ViolationEvent::TYPE_NO_MASK)
            ->pluck('temporary_worker_id')
            ->unique();
        $hairnetWorkers = $uniqueEvents
            ->where('violation_type', ViolationEvent::TYPE_NO_HAIRNET)
            ->pluck('temporary_worker_id')
            ->unique();

        $workersDetected = $workerIds->count();
        $workersWithViolations = $uniqueEvents
            ->pluck('temporary_worker_id')
            ->filter()
            ->unique()
            ->count();

        $missingGloves = $uniqueEvents->where('violation_type', ViolationEvent::TYPE_NO_GLOVES)->count();
        $missingMasks = $uniqueEvents->where('violation_type', ViolationEvent::TYPE_NO_MASK)->count();
        $missingHairnets = $uniqueEvents->where('violation_type', ViolationEvent::TYPE_NO_HAIRNET)->count();

        $glovesCompliance = $this->compliancePercent($workersDetected, $glovesWorkers->count());
        $masksCompliance = $this->compliancePercent($workersDetected, $maskWorkers->count());
        $hairnetsCompliance = $this->compliancePercent($workersDetected, $hairnetWorkers->count());
        $overallCompliance = round(($glovesCompliance + $masksCompliance + $hairnetsCompliance) / 3, 2);

        $averageConfidence = $uniqueEvents->avg('confidence');

        return [
            'unique_workers_detected' => $workersDetected,
            'unique_workers_with_violations' => $workersWithViolations,
            'total_violation_events' => $uniqueEvents->count(),
            'missing_gloves_count' => $missingGloves,
            'missing_masks_count' => $missingMasks,
            'missing_hairnets_count' => $missingHairnets,
            'gloves_compliance_percent' => $glovesCompliance,
            'masks_compliance_percent' => $masksCompliance,
            'hairnets_compliance_percent' => $hairnetsCompliance,
            'overall_compliance_percent' => $overallCompliance,
            'average_confidence' => $averageConfidence === null ? null : round((float) $averageConfidence, 4),
        ];
    }

    public function renderPdf(Report $report): string
    {
        $directory = trim((string) config('camera.report_directory', 'reports'), '/');
        $filename = sprintf('report-%d-%s.pdf', $report->id, $report->period_end->format('Ymd-His'));
        $path = ($directory !== '' ? $directory.'/' : '').$filename;

        $pdf = Pdf::loadView('reports.safety', [
            'report' => $report,
            'generatedAt' => now(),
        ])->setPaper('a4');

        Storage::disk((string) config('camera.report_disk', config('camera.evidence_disk', 'local')))
            ->put($path, $pdf->output());

        return $path;
    }

    private function compliancePercent(int $workersDetected, int $workersMissing): float
    {
        if ($workersDetected <= 0) {
            return 100.0;
        }

        $compliant = max(0, $workersDetected - $workersMissing);

        return round(($compliant / $workersDetected) * 100, 2);
    }
}
