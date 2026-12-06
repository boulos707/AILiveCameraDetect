<!doctype html>
<html lang="en">
<head>
    <meta charset="utf-8">
    <title>{{ $report->name }}</title>
    <style>
        body { font-family: DejaVu Sans, sans-serif; color: #1f2937; font-size: 12px; line-height: 1.4; }
        h1 { margin: 0 0 6px 0; font-size: 24px; color: #111827; }
        h2 { margin: 24px 0 8px 0; font-size: 14px; color: #111827; border-bottom: 1px solid #d1d5db; padding-bottom: 4px; }
        .muted { color: #6b7280; margin: 0; }
        .meta { margin-top: 12px; padding: 10px 12px; background: #f9fafb; border: 1px solid #e5e7eb; }
        .meta p { margin: 2px 0; }
        table { width: 100%; border-collapse: collapse; margin-top: 8px; }
        th, td { border: 1px solid #e5e7eb; padding: 8px; text-align: left; vertical-align: top; }
        th { background: #f3f4f6; font-size: 11px; text-transform: uppercase; letter-spacing: 0.03em; }
        .kpi { width: 25%; display: inline-block; vertical-align: top; margin-top: 10px; }
        .kpi-box { border: 1px solid #e5e7eb; padding: 10px; margin-right: 8px; background: #f9fafb; min-height: 56px; }
        .kpi-label { font-size: 10px; color: #6b7280; text-transform: uppercase; }
        .kpi-value { font-size: 20px; font-weight: bold; color: #111827; margin-top: 4px; }
        .footer { margin-top: 28px; font-size: 10px; color: #6b7280; }
    </style>
</head>
<body>
    <h1>Kitchen Safety Compliance Report</h1>
    <p class="muted">Automated PPE monitoring summary</p>

    <div class="meta">
        <p><strong>Report:</strong> {{ $report->name }}</p>
        <p><strong>Period:</strong> {{ $report->period_start?->format('Y-m-d H:i:s') }} to {{ $report->period_end?->format('Y-m-d H:i:s') }}</p>
        <p><strong>Report type:</strong> {{ ucfirst($report->report_type) }}</p>
        <p><strong>Generated at:</strong> {{ $generatedAt->format('Y-m-d H:i:s') }}</p>
    </div>

    <div style="margin-top: 14px;">
        <div class="kpi"><div class="kpi-box"><div class="kpi-label">Unique workers</div><div class="kpi-value">{{ $report->unique_workers_detected }}</div></div></div>
        <div class="kpi"><div class="kpi-box"><div class="kpi-label">Workers with violations</div><div class="kpi-value">{{ $report->unique_workers_with_violations }}</div></div></div>
        <div class="kpi"><div class="kpi-box"><div class="kpi-label">Violation events</div><div class="kpi-value">{{ $report->total_violation_events }}</div></div></div>
        <div class="kpi"><div class="kpi-box" style="margin-right:0;"><div class="kpi-label">Overall compliance</div><div class="kpi-value">{{ number_format((float) $report->overall_compliance_percent, 2) }}%</div></div></div>
    </div>

    <h2>Violation Counts</h2>
    <table>
        <thead>
            <tr>
                <th>PPE item</th>
                <th>Missing count</th>
                <th>Compliance</th>
            </tr>
        </thead>
        <tbody>
            <tr>
                <td>Gloves</td>
                <td>{{ $report->missing_gloves_count }}</td>
                <td>{{ number_format((float) $report->gloves_compliance_percent, 2) }}%</td>
            </tr>
            <tr>
                <td>Masks</td>
                <td>{{ $report->missing_masks_count }}</td>
                <td>{{ number_format((float) $report->masks_compliance_percent, 2) }}%</td>
            </tr>
            <tr>
                <td>Hairnets</td>
                <td>{{ $report->missing_hairnets_count }}</td>
                <td>{{ number_format((float) $report->hairnets_compliance_percent, 2) }}%</td>
            </tr>
        </tbody>
    </table>

    <h2>How counts are calculated</h2>
    <table>
        <tbody>
            <tr>
                <th style="width: 35%;">Unique workers detected</th>
                <td>Distinct temporary worker IDs present in violation events during the reporting period.</td>
            </tr>
            <tr>
                <th>Violation events</th>
                <td>Stored violation events only. The ingestion layer deduplicates repeated camera frames/events by a unique event key, so repeated frames do not create duplicate counts.</td>
            </tr>
            <tr>
                <th>Compliance</th>
                <td>For each PPE type: (workers detected - workers missing that PPE) / workers detected × 100. Overall compliance is the average of glove, mask, and hairnet compliance.</td>
            </tr>
        </tbody>
    </table>

    <p class="footer">
        AILiveCameraDetect &bull; SafeKitchen monitoring system
    </p>
</body>
</html>
