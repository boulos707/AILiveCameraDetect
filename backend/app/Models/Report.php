<?php

namespace App\Models;

use Illuminate\Database\Eloquent\Factories\HasFactory;
use Illuminate\Database\Eloquent\Model;

class Report extends Model
{
    /** @use HasFactory<\Database\Factories\ReportFactory> */
    use HasFactory;

    public const TYPE_SCHEDULED = 'scheduled';

    protected $fillable = [
        'name',
        'report_type',
        'period_start',
        'period_end',
        'unique_workers_detected',
        'unique_workers_with_violations',
        'total_violation_events',
        'missing_gloves_count',
        'missing_masks_count',
        'missing_hairnets_count',
        'gloves_compliance_percent',
        'masks_compliance_percent',
        'hairnets_compliance_percent',
        'overall_compliance_percent',
        'pdf_path',
        'summary',
    ];

    /**
     * @return array<string, string>
     */
    protected function casts(): array
    {
        return [
            'period_start' => 'datetime',
            'period_end' => 'datetime',
            'unique_workers_detected' => 'integer',
            'unique_workers_with_violations' => 'integer',
            'total_violation_events' => 'integer',
            'missing_gloves_count' => 'integer',
            'missing_masks_count' => 'integer',
            'missing_hairnets_count' => 'integer',
            'gloves_compliance_percent' => 'decimal:2',
            'masks_compliance_percent' => 'decimal:2',
            'hairnets_compliance_percent' => 'decimal:2',
            'overall_compliance_percent' => 'decimal:2',
            'summary' => 'array',
        ];
    }
}
