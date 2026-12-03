<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

/**
 * Week 16 release migration. It is additive only (new tables, nullable
 * columns, one index), so the Week 15 code keeps working against the
 * migrated schema and a rollback can be done by code alone. down() is still
 * provided and is exercised in the rollback rehearsal.
 */
return new class extends Migration
{
    public function up(): void
    {
        Schema::table('tickets', function (Blueprint $table) {
            $table->timestamp('sla_warned_at')->nullable();
            $table->timestamp('sla_breached_at')->nullable();
            // Requester list: WHERE requester_id = ? ORDER BY id DESC (PERF-01).
            $table->index(['requester_id', 'id'], 'tickets_requester_id_id_index');
        });

        Schema::create('notification_outbox', function (Blueprint $table) {
            $table->id();
            $table->string('idempotency_key', 120)->unique();
            $table->foreignId('ticket_id')->nullable()->constrained('tickets');
            $table->string('event', 40);
            $table->foreignId('recipient_id')->constrained('users');
            $table->string('subject', 150);
            $table->string('body', 300);
            $table->string('status', 20)->default('pending');
            $table->unsignedTinyInteger('attempts')->default(0);
            $table->timestamp('next_attempt_at')->nullable();
            $table->string('last_error_code', 40)->nullable();
            $table->string('dead_letter_reason', 40)->nullable();
            $table->string('resolution_note', 300)->nullable();
            $table->timestamp('sent_at')->nullable();
            $table->string('correlation_id', 64)->nullable();
            $table->timestamps();

            $table->index(['status', 'next_attempt_at']);
        });

        Schema::create('job_runs', function (Blueprint $table) {
            $table->id();
            $table->string('job', 40);
            $table->string('trigger', 20);
            $table->string('status', 20);
            $table->json('stats')->nullable();
            $table->timestamp('started_at');
            $table->timestamp('finished_at')->nullable();
            $table->unsignedInteger('duration_ms')->default(0);
            $table->string('correlation_id', 64)->nullable();

            $table->index(['job', 'id']);
        });

        Schema::create('support_summaries', function (Blueprint $table) {
            $table->id();
            $table->date('date');
            $table->string('trigger', 20);
            $table->json('data');
            $table->timestamps();

            $table->index('date');
        });
    }

    public function down(): void
    {
        Schema::dropIfExists('support_summaries');
        Schema::dropIfExists('job_runs');
        Schema::dropIfExists('notification_outbox');

        Schema::table('tickets', function (Blueprint $table) {
            $table->dropIndex('tickets_requester_id_id_index');
            $table->dropColumn(['sla_warned_at', 'sla_breached_at']);
        });
    }
};
