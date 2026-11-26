<?php

namespace Database\Seeders;

use App\Models\CameraSession;
use Illuminate\Database\Seeder;

class CameraSessionSeeder extends Seeder
{
    /**
     * Seed the application's database.
     */
    public function run(): void
    {
        CameraSession::factory()->count(3)->create();
    }
}
