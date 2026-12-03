<?php

namespace App\Console\Commands;

use App\Services\JobRunner;
use Illuminate\Console\Command;

/**
 * Week 16: run one automation job by hand (the scheduler calls the same code).
 *
 *   php artisan helpdesk:run-job sla-scan
 *   php artisan helpdesk:run-job dispatch-notifications
 *   php artisan helpdesk:run-job daily-summary
 */
class RunHelpdeskJob extends Command
{
    protected $signature = 'helpdesk:run-job {job : sla-scan | dispatch-notifications | daily-summary} {--trigger=manual}';

    protected $description = 'Run one help desk automation job and record it in job_runs';

    public function handle(JobRunner $runner): int
    {
        $job = (string) $this->argument('job');
        if (! in_array($job, JobRunner::JOBS, true)) {
            $this->error('Unknown job. Use one of: '.implode(', ', JobRunner::JOBS));

            return self::INVALID;
        }

        $run = $runner->run($job, (string) $this->option('trigger'));
        if ($run === null) {
            $this->warn("{$job} skipped: a previous run is still active.");

            return self::SUCCESS;
        }

        $this->line(sprintf('%s %s in %d ms %s', $job, $run->status, $run->duration_ms, json_encode($run->stats)));

        return $run->status === 'ok' ? self::SUCCESS : self::FAILURE;
    }
}
