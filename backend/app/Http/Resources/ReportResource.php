<?php

namespace App\Http\Resources;

use Illuminate\Http\Request;
use Illuminate\Http\Resources\Json\JsonResource;

class ReportResource extends JsonResource
{
    /**
     * @return array<string, mixed>
     */
    public function toArray(Request $request): array
    {
        return [
            'id' => $this->id,
            'name' => $this->name,
            'report_type' => $this->report_type,
            'period_start' => $this->period_start?->toIso8601String(),
            'period_end' => $this->period_end?->toIso8601String(),
            'unique_workers_detected' => $this->unique_workers_detected,
            'unique_workers_with_violations' => $this->unique_workers_with_violations,
            'total_violation_events' => $this->total_violation_events,
            'missing_gloves_count' => $this->missing_gloves_count,
            'missing_masks_count' => $this->missing_masks_count,
            'missing_hairnets_count' => $this->missing_hairnets_count,
            'gloves_compliance_percent' => (float) $this->gloves_compliance_percent,
            'masks_compliance_percent' => (float) $this->masks_compliance_percent,
            'hairnets_compliance_percent' => (float) $this->hairnets_compliance_percent,
            'overall_compliance_percent' => (float) $this->overall_compliance_percent,
            'pdf_path' => $this->pdf_path,
            'download_url' => route('api.reports.download', $this->resource),
            'summary' => $this->summary,
            'created_at' => $this->created_at?->toIso8601String(),
        ];
    }
}
