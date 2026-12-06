<?php

namespace App\Http\Controllers\Api;

use App\Http\Controllers\Controller;
use App\Http\Resources\ReportResource;
use App\Models\Report;
use App\Services\ReportService;
use Illuminate\Http\JsonResponse;
use Illuminate\Http\Request;
use Illuminate\Http\Resources\Json\JsonResource;
use Illuminate\Support\Carbon;
use Illuminate\Support\Facades\Storage;
use Symfony\Component\HttpFoundation\Response;
use Symfony\Component\HttpFoundation\StreamedResponse;

class ReportController extends Controller
{
    public function __construct(private readonly ReportService $reports) {}

    public function index(Request $request): JsonResponse
    {
        $perPage = max(1, min((int) $request->query('per_page', 15), 100));

        $reports = Report::query()
            ->latest('period_end')
            ->paginate($perPage)
            ->withQueryString();

        return response()->json([
            'data' => ReportResource::collection($reports->items())->resolve(),
            'current_page' => $reports->currentPage(),
            'last_page' => $reports->lastPage(),
            'per_page' => $reports->perPage(),
            'total' => $reports->total(),
        ]);
    }

    public function show(Report $report): JsonResource
    {
        return new ReportResource($report);
    }

    public function store(Request $request): JsonResponse
    {
        $validated = $request->validate([
            'hours' => ['nullable', 'integer', 'min:1', 'max:168'],
            'at' => ['nullable', 'date'],
        ]);

        $hours = (int) ($validated['hours'] ?? 2);
        $periodEnd = isset($validated['at']) ? Carbon::parse((string) $validated['at']) : now();

        $report = $this->reports->generate($periodEnd, $hours, Report::TYPE_SCHEDULED);

        return (new ReportResource($report))
            ->response()
            ->setStatusCode(Response::HTTP_CREATED);
    }

    public function download(Report $report): StreamedResponse
    {
        $path = $report->pdf_path;

        if (! is_string($path) || $path === '') {
            abort(Response::HTTP_NOT_FOUND, 'Report PDF not found.');
        }

        $disk = Storage::disk((string) config('camera.report_disk', config('camera.evidence_disk', 'local')));

        if (! $disk->exists($path)) {
            abort(Response::HTTP_NOT_FOUND, 'Report PDF not found.');
        }

        $filename = sprintf('safety-report-%s.pdf', $report->period_end?->format('Ymd-His') ?? $report->id);

        return $disk->download($path, $filename, [
            'Content-Type' => 'application/pdf',
        ]);
    }
}
