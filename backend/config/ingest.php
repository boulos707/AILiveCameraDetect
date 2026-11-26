<?php

return [

    /*
    |--------------------------------------------------------------------------
    | Violation Event Ingest Key
    |--------------------------------------------------------------------------
    |
    | The Python camera service authenticates with this key via the
    | X-Ingest-Key header. It is deliberately separate from Sanctum tokens,
    | which authenticate dashboard users.
    |
    */

    'api_key' => env('INGEST_API_KEY'),

];
