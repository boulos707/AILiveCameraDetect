<?php

return [

    /*
    |--------------------------------------------------------------------------
    | Camera Service Integration
    |--------------------------------------------------------------------------
    |
    | Laravel remains a separate process from the Python camera service. These
    | URLs are used only for recovery polling and optional evidence snapshots.
    |
    */

    'events_url' => env('CAMERA_EVENTS_URL', 'http://127.0.0.1:8000/api/detection/events'),

    'snapshot_url' => env('CAMERA_SNAPSHOT_URL', 'http://127.0.0.1:8000/api/camera/snapshot'),

    'connect_timeout' => (float) env('CAMERA_CONNECT_TIMEOUT', 2),

    'timeout' => (float) env('CAMERA_TIMEOUT', 5),

    'session_reference' => env('CAMERA_SESSION_REFERENCE', 'kitchen-camera-01'),

    'session_name' => env('CAMERA_SESSION_NAME', 'Kitchen Camera 01'),

    'session_location' => env('CAMERA_SESSION_LOCATION', 'Main kitchen'),

    'evidence_disk' => env('EVIDENCE_DISK', 'local'),

    'evidence_directory' => env('EVIDENCE_DIRECTORY', 'evidence'),

    'report_disk' => env('REPORT_DISK', env('EVIDENCE_DISK', 'local')),

    'report_directory' => env('REPORT_DIRECTORY', 'reports'),

];
