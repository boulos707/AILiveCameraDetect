<?php

namespace App\Services;

use App\Http\Resources\ViolationEventResource;
use App\Models\CameraSession;
use App\Models\ViolationEvent;
use Illuminate\Support\Carbon;

class MonitoringStatisticsService
{
    /**
     * @return array<string, mixed>
     */
    public function summarize(): array
    {
        $totalEvents = ViolationEvent::count();
        $eventsToday = ViolationEvent::whereDate('occurred_at', today())->count();
        $uniqueWorkers = ViolationEvent::distinct()->count('temporary_worker_id');
        $averageConfidence = ViolationEvent::avg('confidence');
        $lastEventAt = ViolationEvent::max('occurred_at');

        $byType = ViolationEvent::query()
            ->selectRaw('violation_type, COUNT(*) as event_count')
            ->groupBy('violation_type')
            ->orderByDesc('event_count')
            ->pluck('event_count', 'violation_type')
            ->map(fn ($count) => (int) $count)
            ->all();

        $byDay = ViolationEvent::query()
            ->selectRaw('DATE(occurred_at) as event_date, COUNT(*) as event_count')
            ->groupByRaw('DATE(occurred_at)')
            ->orderBy('event_date')
            ->get()
            ->map(fn ($row) => [
                'date' => (string) $row->event_date,
                'count' => (int) $row->event_count,
            ])
            ->all();

        $latestEvents = ViolationEvent::query()
            ->with('cameraSession')
            ->latest('occurred_at')
            ->limit(5)
            ->get();

        return [
            'total_events' => $totalEvents,
            'events_today' => $eventsToday,
            'unique_workers' => $uniqueWorkers,
            'average_confidence' => $averageConfidence === null ? null : round((float) $averageConfidence, 4),
            'last_event_at' => $lastEventAt === null ? null : Carbon::parse((string) $lastEventAt)->toIso8601String(),
            'by_type' => $byType,
            'by_day' => $byDay,
            'active_camera_sessions' => CameraSession::active()->count(),
            'latest_events' => ViolationEventResource::collection($latestEvents)->resolve(),
        ];
    }
}
