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
        Schema::create('reports', function (Blueprint $table): void {
            $table->id();
            $table->string('name');
            $table->string('report_type', 32)->default('scheduled');
            $table->timestamp('period_start')->index();
            $table->timestamp('period_end')->index();
            $table->unsignedInteger('unique_workers_detected')->default(0);
            $table->unsignedInteger('unique_workers_with_violations')->default(0);
            $table->unsignedInteger('total_violation_events')->default(0);
            $table->unsignedInteger('missing_gloves_count')->default(0);
            $table->unsignedInteger('missing_masks_count')->default(0);
            $table->unsignedInteger('missing_hairnets_count')->default(0);
            $table->decimal('gloves_compliance_percent', 5, 2)->default(0);
            $table->decimal('masks_compliance_percent', 5, 2)->default(0);
            $table->decimal('hairnets_compliance_percent', 5, 2)->default(0);
            $table->decimal('overall_compliance_percent', 5, 2)->default(0);
            $table->string('pdf_path')->nullable();
            $table->json('summary')->nullable();
            $table->timestamps();

            $table->unique(['period_start', 'period_end', 'report_type'], 'reports_period_unique');
        });
    }

    /**
     * Reverse the migrations.
     */
    public function down(): void
    {
        Schema::dropIfExists('reports');
    }
};
