<?php

namespace Database\Seeders;

use App\Models\CameraSession;
use App\Models\ViolationEvent;
use Illuminate\Database\Seeder;

class ViolationEventSeeder extends Seeder
{
    /**
     * Seed the application's database.
     */
    public function run(): void
    {
        CameraSession::all()->each(
            fn (CameraSession $session) => ViolationEvent::factory()
                ->count(8)
                ->for($session)
                ->create(),
        );
    }
}
