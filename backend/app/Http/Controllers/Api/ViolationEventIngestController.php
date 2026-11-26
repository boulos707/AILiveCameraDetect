<?php

namespace App\Http\Controllers\Api;

use App\Http\Controllers\Controller;
use App\Http\Requests\Api\IngestViolationEventsRequest;
use App\Models\ViolationEvent;
use App\Services\ViolationEventIngestService;
use Illuminate\Http\JsonResponse;
use Symfony\Component\HttpFoundation\Response;

class ViolationEventIngestController extends Controller
{
    public function __construct(private readonly ViolationEventIngestService $ingestService) {}

    public function store(IngestViolationEventsRequest $request): JsonResponse
    {
        $result = $this->ingestService->ingest(
            $request->validated(),
            ViolationEvent::SOURCE_WEBHOOK,
        );

        return response()->json(array_merge([
            'message' => 'Violation events accepted.',
        ], $result), Response::HTTP_CREATED);
    }
}
