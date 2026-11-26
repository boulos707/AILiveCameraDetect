<?php

namespace App\Models;

use Database\Factories\ViolationEventFactory;
use Illuminate\Database\Eloquent\Attributes\Scope;
use Illuminate\Database\Eloquent\Builder;
use Illuminate\Database\Eloquent\Factories\HasFactory;
use Illuminate\Database\Eloquent\Model;
use Illuminate\Database\Eloquent\Relations\BelongsTo;

class ViolationEvent extends Model
{
    /** @use HasFactory<ViolationEventFactory> */
    use HasFactory;

    public const TYPE_NO_GLOVES = 'NO-Gloves';

    public const TYPE_NO_MASK = 'NO-Mask';

    public const TYPE_NO_HAIRNET = 'NO-Hairnet';

    public const TYPES = [
        self::TYPE_NO_GLOVES,
        self::TYPE_NO_MASK,
        self::TYPE_NO_HAIRNET,
    ];

    public const SOURCE_WEBHOOK = 'webhook';

    public const SOURCE_POLLING = 'polling';

    protected $fillable = [
        'camera_session_id',
        'event_key',
        'source_event_id',
        'source',
        'temporary_worker_id',
        'track_id',
        'violation_type',
        'confidence',
        'frames_confirmed',
        'bounding_box',
        'occurred_at',
        'received_at',
        'evidence_path',
    ];

    protected function casts(): array
    {
        return [
            'track_id' => 'integer',
            'frames_confirmed' => 'integer',
            'confidence' => 'decimal:4',
            'bounding_box' => 'array',
            'occurred_at' => 'datetime',
            'received_at' => 'datetime',
        ];
    }

    /**
     * @return BelongsTo<CameraSession, $this>
     */
    public function cameraSession(): BelongsTo
    {
        return $this->belongsTo(CameraSession::class);
    }

    /**
     * @param  Builder<ViolationEvent>  $query
     * @return Builder<ViolationEvent>
     */
    #[Scope]
    protected function ofType(Builder $query, string $violationType): Builder
    {
        return $query->where('violation_type', $violationType);
    }

    /**
     * @param  Builder<ViolationEvent>  $query
     * @return Builder<ViolationEvent>
     */
    #[Scope]
    protected function occurredBetween(Builder $query, ?string $from, ?string $to): Builder
    {
        return $query
            ->when($from !== null, fn (Builder $builder) => $builder->where('occurred_at', '>=', $from.' 00:00:00'))
            ->when($to !== null, fn (Builder $builder) => $builder->where('occurred_at', '<=', $to.' 23:59:59'));
    }
}
