<?php

namespace App\Http\Requests\Api;

use App\Models\ViolationEvent;
use Illuminate\Foundation\Http\FormRequest;
use Illuminate\Validation\Rule;

class IngestViolationEventsRequest extends FormRequest
{
    /**
     * Determine if the user is authorized to make this request.
     */
    public function authorize(): bool
    {
        return true;
    }

    /**
     * Get the validation rules that apply to the request.
     *
     * @return array<string, mixed>
     */
    public function rules(): array
    {
        return [
            'session.reference' => ['required', 'string', 'max:128'],
            'session.name' => ['required', 'string', 'max:128'],
            'session.location' => ['nullable', 'string', 'max:128'],
            'events' => ['required', 'array', 'min:1', 'max:200'],
            'events.*.event_id' => ['required', 'integer', 'min:0'],
            'events.*.worker_id' => ['required', 'string', 'max:64', 'regex:/^[A-Za-z0-9_-]+$/'],
            'events.*.track_id' => ['nullable', 'integer', 'min:0'],
            'events.*.violation_type' => ['required', Rule::in(ViolationEvent::TYPES)],
            'events.*.timestamp' => ['required', 'date'],
            'events.*.confidence' => ['required', 'numeric', 'min:0', 'max:1'],
            'events.*.frames_confirmed' => ['nullable', 'integer', 'min:1', 'max:1000'],
            'events.*.box' => ['nullable', 'array'],
            'events.*.box.x1' => ['required_with:events.*.box', 'integer', 'min:0'],
            'events.*.box.y1' => ['required_with:events.*.box', 'integer', 'min:0'],
            'events.*.box.x2' => ['required_with:events.*.box', 'integer', 'min:0'],
            'events.*.box.y2' => ['required_with:events.*.box', 'integer', 'min:0'],
            'events.*.evidence_path' => [
                'nullable',
                'string',
                'max:512',
                'regex:/^(?:evidence\/|https?:\/\/)/',
            ],
        ];
    }
}
