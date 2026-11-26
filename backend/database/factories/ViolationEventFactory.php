<?php

namespace Database\Factories;

use App\Models\CameraSession;
use App\Models\ViolationEvent;
use Illuminate\Database\Eloquent\Factories\Factory;
use Illuminate\Support\Str;

/**
 * @extends Factory<ViolationEvent>
 */
class ViolationEventFactory extends Factory
{
    /**
     * Define the model's default state.
     *
     * @return array<string, mixed>
     */
    public function definition(): array
    {
        return [
            'camera_session_id' => CameraSession::factory(),
            'event_key' => Str::uuid()->toString(),
            'source_event_id' => (string) fake()->unique()->numberBetween(1, 100000),
            'source' => ViolationEvent::SOURCE_WEBHOOK,
            'temporary_worker_id' => 'worker-'.str_pad((string) fake()->numberBetween(1, 20), 3, '0', STR_PAD_LEFT),
            'track_id' => fake()->numberBetween(1, 20),
            'violation_type' => fake()->randomElement(ViolationEvent::TYPES),
            'confidence' => fake()->randomFloat(4, 0.4, 0.99),
            'frames_confirmed' => fake()->numberBetween(1, 5),
            'bounding_box' => [
                'x1' => fake()->numberBetween(0, 200),
                'y1' => fake()->numberBetween(0, 200),
                'x2' => fake()->numberBetween(300, 600),
                'y2' => fake()->numberBetween(300, 600),
            ],
            'occurred_at' => fake()->dateTimeBetween('-1 week', 'now'),
            'received_at' => now(),
        ];
    }
}
