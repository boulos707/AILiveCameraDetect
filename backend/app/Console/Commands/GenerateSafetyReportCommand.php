<?php

namespace App\Console\Commands;

use App\Models\Report;
use App\Services\ReportService;
use Illuminate\Console\Attributes\Description;
use Illuminate\Console\Attributes\Signature;
use Illuminate\Console\Command;
use Illuminate\Support\Carbon;

#[Signature('reports:generate {--hours=2 : Reporting window in hours} {--at= : End time for the report window (ISO8601 or Y-m-d H:i)}')]
#[Description('Generate a kitchen safety compliance report for a fixed time window.')]
class GenerateSafetyReportCommand extends Command
{
    public function __construct(private readonly ReportService $reports)
    {
        parent::__construct();
    }

    public function handle(): int
    {
        $hours = max(1, (int) $this->option('hours'));
        $at = $this->option('at');
        $periodEnd = is_string($at) && trim($at) !== '' ? Carbon::parse($at) : now();

        $report = $this->reports->generate($periodEnd, $hours, Report::TYPE_SCHEDULED);

        $this->info(sprintf(
            'Report #%d generated (%s to %s). Workers: %d, violations: %d, compliance: %s%%.',
            $report->id,
            $report->period_start?->toDateTimeString(),
            $report->period_end?->toDateTimeString(),
            $report->unique_workers_detected,
            $report->total_violation_events,
            $report->overall_compliance_percent,
        ));

        return self::SUCCESS;
    }
}
