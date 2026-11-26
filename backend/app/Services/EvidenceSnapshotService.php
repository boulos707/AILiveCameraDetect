<?php

namespace App\Services;

use App\Models\ViolationEvent;
use Illuminate\Support\Facades\Http;
use Illuminate\Support\Facades\Log;
use Illuminate\Support\Facades\Storage;
use Throwable;

class EvidenceSnapshotService
{
    /**
     * Fetch the latest annotated frame and attach it to the stored event.
     *
     * A missing or unavailable snapshot must never reject the violation event.
     */
    public function capture(ViolationEvent $event): ?string
    {
        try {
            $response = Http::connectTimeout((float) config('camera.connect_timeout'))
                ->timeout((float) config('camera.timeout'))
                ->get((string) config('camera.snapshot_url'));

            if (! $response->successful() || $response->body() === '') {
                return null;
            }

            $contentType = strtolower((string) $response->header('Content-Type'));

            if ($contentType !== '' && ! str_contains($contentType, 'image/jpeg')) {
                return null;
            }

            $directory = trim((string) config('camera.evidence_directory'), '/');
            $path = ($directory !== '' ? $directory.'/' : '').$event->event_key.'.jpg';

            Storage::disk((string) config('camera.evidence_disk'))->put($path, $response->body());

            $event->forceFill(['evidence_path' => $path])->save();

            return $path;
        } catch (Throwable $exception) {
            Log::warning('Could not capture evidence for event '.$event->event_key.': '.$exception->getMessage());

            return null;
        }
    }
}
