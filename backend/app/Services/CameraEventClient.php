<?php

namespace App\Services;

use App\Models\ViolationEvent;
use Illuminate\Support\Facades\Http;
use Illuminate\Support\Facades\Log;
use Throwable;

class CameraEventClient
{
    public function __construct(private readonly ViolationEventIngestService $ingestService) {}

    /**
     * Poll the camera service and persist any events Laravel has not seen.
     *
     * @return array{fetched: int, created: int, duplicates: int, received: int}
     */
    public function sync(): array
    {
        $events = $this->fetchEvents();

        if ($events === []) {
            return [
                'fetched' => 0,
                'created' => 0,
                'duplicates' => 0,
                'received' => 0,
            ];
        }

        $result = $this->ingestService->ingest([
            'session' => [
                'reference' => config('camera.session_reference'),
                'name' => config('camera.session_name'),
                'location' => config('camera.session_location'),
            ],
            'events' => $events,
        ], ViolationEvent::SOURCE_POLLING);

        return array_merge(['fetched' => count($events)], $result);
    }

    /**
     * @return array<int, array<string, mixed>>
     */
    private function fetchEvents(): array
    {
        try {
            $response = Http::connectTimeout((float) config('camera.connect_timeout'))
                ->timeout((float) config('camera.timeout'))
                ->get((string) config('camera.events_url'));

            if (! $response->successful()) {
                Log::warning('Camera event poll failed with status '.$response->status());

                return [];
            }

            $events = $response->json('events', []);

            return is_array($events) ? $events : [];
        } catch (Throwable $exception) {
            Log::warning('Camera event poll failed: '.$exception->getMessage());

            return [];
        }
    }
}
