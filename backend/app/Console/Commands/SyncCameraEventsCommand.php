<?php

namespace App\Console\Commands;

use App\Services\CameraEventClient;
use Illuminate\Console\Attributes\Description;
use Illuminate\Console\Attributes\Signature;
use Illuminate\Console\Command;

#[Signature('camera:sync-events')]
#[Description('Poll the Python camera service and store any missed violation events.')]
class SyncCameraEventsCommand extends Command
{
    public function __construct(private readonly CameraEventClient $cameraEvents)
    {
        parent::__construct();
    }

    /**
     * Execute the console command.
     */
    public function handle(): int
    {
        $result = $this->cameraEvents->sync();

        $this->info(sprintf(
            'Fetched %d event(s): %d stored, %d already known.',
            $result['fetched'],
            $result['created'],
            $result['duplicates'],
        ));

        return self::SUCCESS;
    }
}
