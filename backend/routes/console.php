<?php

use App\Console\Commands\GenerateSafetyReportCommand;
use App\Console\Commands\SyncCameraEventsCommand;
use Illuminate\Foundation\Inspiring;
use Illuminate\Support\Facades\Artisan;
use Illuminate\Support\Facades\Schedule;

Artisan::command('inspire', function () {
    $this->comment(Inspiring::quote());
})->purpose('Display an inspiring quote');

Schedule::command(SyncCameraEventsCommand::class)
    ->everyMinute()
    ->withoutOverlapping(5);

Schedule::command(GenerateSafetyReportCommand::class)
    ->everyTwoHours()
    ->withoutOverlapping(30);
