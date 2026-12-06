<?php

use App\Http\Controllers\Api\AuthController;
use App\Http\Controllers\Api\MonitoringStatisticsController;
use App\Http\Controllers\Api\ReportController;
use App\Http\Controllers\Api\ViolationEventIngestController;
use App\Http\Controllers\Api\ViolationHistoryController;
use Illuminate\Support\Facades\Route;

Route::prefix('v1')->group(function (): void {
    Route::post('auth/register', [AuthController::class, 'register']);
    Route::post('auth/login', [AuthController::class, 'login']);

    Route::post('ingest/violation-events', [ViolationEventIngestController::class, 'store'])
        ->middleware('ingest.key');

    Route::middleware('auth:sanctum')->group(function (): void {
        Route::post('auth/logout', [AuthController::class, 'logout']);
        Route::get('auth/me', [AuthController::class, 'me']);

        Route::get('monitoring/statistics', [MonitoringStatisticsController::class, 'index']);

        Route::get('violations', [ViolationHistoryController::class, 'index']);
        Route::get('violations/{violationEvent}/evidence', [ViolationHistoryController::class, 'evidence'])
            ->name('api.violations.evidence');
        Route::get('violations/{violationEvent}', [ViolationHistoryController::class, 'show']);

        Route::get('reports', [ReportController::class, 'index']);
        Route::post('reports', [ReportController::class, 'store']);
        Route::get('reports/{report}', [ReportController::class, 'show']);
        Route::get('reports/{report}/download', [ReportController::class, 'download'])
            ->name('api.reports.download');
    });
});
