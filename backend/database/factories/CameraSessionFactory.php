<?php

namespace Database\Factories;

use App\Models\CameraSession;
use Illuminate\Database\Eloquent\Factories\Factory;
use Illuminate\Support\Str;

/**
 * @extends Factory<CameraSession>
 */
class CameraSessionFactory extends Factory
{
    /**
     * Define the model's default state.
     *
     * @return array<string, mixed>
     */
    public function definition(): array
    {
        return [
            'reference' => 'camera-'.Str::lower(Str::random(8)),
            'name' => 'Kitchen Camera '.fake()->numberBetween(1, 9),
            'location' => fake()->randomElement(['Main kitchen', 'Prep station', 'Cooking line']),
            'status' => CameraSession::STATUS_ACTIVE,
            'started_at' => fake()->dateTimeBetween('-1 week', 'now'),
        ];
    }
}
