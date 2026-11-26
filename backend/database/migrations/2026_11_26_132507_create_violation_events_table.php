<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

return new class extends Migration
{
    /**
     * Run the migrations.
     */
    public function up(): void
    {
        Schema::create('violation_events', function (Blueprint $table): void {
            $table->id();
            $table->foreignId('camera_session_id')
                ->nullable()
                ->constrained('camera_sessions')
                ->nullOnDelete();
            $table->string('event_key')->unique();
            $table->string('source_event_id');
            $table->string('source', 32)->default('webhook');
            $table->string('temporary_worker_id', 64);
            $table->unsignedInteger('track_id')->nullable();
            $table->string('violation_type', 64);
            $table->decimal('confidence', 5, 4);
            $table->unsignedInteger('frames_confirmed')->default(1);
            $table->json('bounding_box')->nullable();
            $table->timestamp('occurred_at')->index();
            $table->timestamp('received_at');
            $table->string('evidence_path')->nullable();
            $table->timestamps();

            $table->index(['violation_type', 'occurred_at']);
            $table->index(['temporary_worker_id', 'occurred_at']);
        });
    }

    /**
     * Reverse the migrations.
     */
    public function down(): void
    {
        Schema::dropIfExists('violation_events');
    }
};
