<?php

namespace App\Models;

use Database\Factories\CameraSessionFactory;
use Illuminate\Database\Eloquent\Attributes\Scope;
use Illuminate\Database\Eloquent\Builder;
use Illuminate\Database\Eloquent\Factories\HasFactory;
use Illuminate\Database\Eloquent\Model;
use Illuminate\Database\Eloquent\Relations\HasMany;

class CameraSession extends Model
{
    /** @use HasFactory<CameraSessionFactory> */
    use HasFactory;

    public const STATUS_ACTIVE = 'active';

    public const STATUS_ENDED = 'ended';

    protected $fillable = [
        'reference',
        'name',
        'location',
        'status',
        'started_at',
        'ended_at',
    ];

    protected function casts(): array
    {
        return [
            'started_at' => 'datetime',
            'ended_at' => 'datetime',
        ];
    }

    /**
     * @return HasMany<ViolationEvent, $this>
     */
    public function violationEvents(): HasMany
    {
        return $this->hasMany(ViolationEvent::class);
    }

    /**
     * @param  Builder<CameraSession>  $query
     * @return Builder<CameraSession>
     */
    #[Scope]
    protected function active(Builder $query): Builder
    {
        return $query->where('status', self::STATUS_ACTIVE);
    }
}
