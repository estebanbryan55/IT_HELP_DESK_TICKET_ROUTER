<?php

namespace App\Services;

use App\Models\JobRun;
use Illuminate\Support\Facades\Cache;
use Illuminate\Support\Facades\Context;
use Illuminate\Support\Facades\Log;
use Illuminate\Support\Str;
use InvalidArgumentException;
use Throwable;

/**
 * Week 16: runs an automation job with an overlap guard and records every
 * run in job_runs, which feeds /health (scheduler heartbeat) and /ops/jobs.
 */
class JobRunner
{
    public const JOBS = ['sla-scan', 'dispatch-notifications', 'daily-summary'];

    public function __construct(
        private readonly SlaMonitor $sla,
        private readonly NotificationOutbox $outbox,
        private readonly SupportSummaryService $summaries,
    ) {}

    /** Returns null when skipped because the previous run of the same job is still active. */
    public function run(string $job, string $trigger): ?JobRun
    {
        $work = match ($job) {
            'sla-scan' => fn () => $this->sla->scan(),
            'dispatch-notifications' => fn () => $this->outbox->dispatchDue(),
            'daily-summary' => fn () => ['summary_id' => $this->summaries->generate($trigger)->id],
            default => throw new InvalidArgumentException("Unknown job {$job}"),
        };

        $cid = Context::get('correlation_id') ?? 'job-'.Str::uuid();
        Context::add('correlation_id', $cid);

        $lock = Cache::lock("helpdesk-job:{$job}", 600);
        if (! $lock->get()) {
            Log::warning('job.skipped_overlap', ['job' => $job, 'trigger' => $trigger]);

            return null;
        }

        $started = now();
        $t0 = microtime(true);
        try {
            $stats = $work();
            $status = 'ok';
        } catch (Throwable $e) {
            // Only the exception class is stored; the message may contain data.
            $stats = ['error' => class_basename($e)];
            $status = 'failed';
            Log::error('job.failed', ['job' => $job, 'exception' => $e::class]);
            report($e);
        } finally {
            $lock->release();
        }

        $run = JobRun::create([
            'job' => $job,
            'trigger' => $trigger,
            'status' => $status,
            'stats' => $stats,
            'started_at' => $started,
            'finished_at' => now(),
            'duration_ms' => (int) round((microtime(true) - $t0) * 1000),
            'correlation_id' => $cid,
        ]);

        // Keep the table bounded: the newest 500 runs per job are enough for review.
        $cutoff = JobRun::where('job', $job)->orderByDesc('id')->skip(500)->value('id');
        if ($cutoff !== null) {
            JobRun::where('job', $job)->where('id', '<=', $cutoff)->delete();
        }

        Log::info('job.completed', ['job' => $job, 'trigger' => $trigger, 'status' => $status, 'duration_ms' => $run->duration_ms, ...$stats]);

        return $run;
    }
}
