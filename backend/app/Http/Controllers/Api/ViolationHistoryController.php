<?php

namespace App\Http\Controllers\Api;

use App\Http\Controllers\Controller;
use App\Http\Requests\Api\ViolationHistoryRequest;
use App\Http\Resources\ViolationEventCollection;
use App\Http\Resources\ViolationEventResource;
use App\Models\ViolationEvent;
use Illuminate\Http\Resources\Json\JsonResource;
use Illuminate\Support\Facades\Storage;
use Symfony\Component\HttpFoundation\Response;

class ViolationHistoryController extends Controller
{
    public function index(ViolationHistoryRequest $request): ViolationEventCollection
    {
        $validated = $request->validated();

        $query = ViolationEvent::query()->with('cameraSession');

        if (isset($validated['violation_type'])) {
            $query->ofType($validated['violation_type']);
        }

        if (isset($validated['from']) || isset($validated['to'])) {
            $query->occurredBetween($validated['from'] ?? null, $validated['to'] ?? null);
        }

        $events = $query
            ->latest('occurred_at')
            ->paginate((int) ($validated['per_page'] ?? 15))
            ->withQueryString();

        return new ViolationEventCollection($events);
    }

    public function show(ViolationEvent $violationEvent): JsonResource
    {
        $violationEvent->loadMissing('cameraSession');

        return new ViolationEventResource($violationEvent);
    }

    public function evidence(ViolationEvent $violationEvent): Response
    {
        $path = $violationEvent->evidence_path;

        if (! is_string($path) || $path === '') {
            abort(Response::HTTP_NOT_FOUND, 'Evidence screenshot not found.');
        }

        if (str_starts_with($path, 'http://') || str_starts_with($path, 'https://')) {
            return redirect()->away($path);
        }

        $disk = Storage::disk((string) config('camera.evidence_disk'));

        if (! $disk->exists($path)) {
            abort(Response::HTTP_NOT_FOUND, 'Evidence screenshot not found.');
        }

        return response($disk->get($path), Response::HTTP_OK, [
            'Content-Type' => 'image/jpeg',
            'Cache-Control' => 'private, no-store',
        ]);
    }
}
