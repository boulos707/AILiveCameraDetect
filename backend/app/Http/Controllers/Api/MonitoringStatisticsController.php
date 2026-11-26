<?php

namespace App\Http\Controllers\Api;

use App\Http\Controllers\Controller;
use App\Services\MonitoringStatisticsService;
use Illuminate\Http\JsonResponse;

class MonitoringStatisticsController extends Controller
{
    public function __construct(private readonly MonitoringStatisticsService $statisticsService) {}

    public function index(): JsonResponse
    {
        return response()->json($this->statisticsService->summarize());
    }
}
