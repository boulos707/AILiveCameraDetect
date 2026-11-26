<?php

namespace App\Http\Resources;

use Illuminate\Http\Request;
use Illuminate\Http\Resources\Json\JsonResource;

class ViolationEventResource extends JsonResource
{
    /**
     * Transform the resource into an array.
     *
     * @return array<string, mixed>
     */
    public function toArray(Request $request): array
    {
        return [
            'id' => $this->id,
            'event_key' => $this->event_key,
            'source_event_id' => $this->source_event_id,
            'source' => $this->source,
            'camera_session_id' => $this->camera_session_id,
            'camera_name' => $this->whenLoaded('cameraSession', fn () => $this->cameraSession->name),
            'camera_location' => $this->whenLoaded('cameraSession', fn () => $this->cameraSession->location),
            'temporary_worker_id' => $this->temporary_worker_id,
            'track_id' => $this->track_id,
            'violation_type' => $this->violation_type,
            'confidence' => $this->confidence,
            'frames_confirmed' => $this->frames_confirmed,
            'bounding_box' => $this->bounding_box,
            'occurred_at' => $this->occurred_at?->toIso8601String(),
            'received_at' => $this->received_at?->toIso8601String(),
            'evidence_path' => $this->evidence_path,
            'evidence_url' => $this->evidence_path
                ? route('api.violations.evidence', $this->resource)
                : null,
        ];
    }
}
