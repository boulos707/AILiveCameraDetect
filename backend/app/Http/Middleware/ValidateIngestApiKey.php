<?php

namespace App\Http\Middleware;

use Closure;
use Illuminate\Http\Request;
use Symfony\Component\HttpFoundation\Response;

class ValidateIngestApiKey
{
    /**
     * Handle an incoming request.
     *
     * @param  Closure(Request): (Response)  $next
     */
    public function handle(Request $request, Closure $next): Response
    {
        $configuredKey = config('ingest.api_key');
        $providedKey = $request->header('X-Ingest-Key');

        if (! is_string($configuredKey) || $configuredKey === '' ||
            ! is_string($providedKey) || ! hash_equals($configuredKey, $providedKey)) {
            return response()->json(['message' => 'Invalid ingest API key.'], Response::HTTP_UNAUTHORIZED);
        }

        return $next($request);
    }
}
