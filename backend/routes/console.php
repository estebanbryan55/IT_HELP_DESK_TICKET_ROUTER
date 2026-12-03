<?php

use App\Models\IntegrationNonce;
use Illuminate\Support\Facades\Schedule;

// Replay protection only needs nonces younger than the signature tolerance window;
// older rows are rejected by the timestamp check anyway, so prune them hourly.
Schedule::call(fn () => IntegrationNonce::where(
    'received_at', '<', now()->subSeconds(2 * config('security.integration.tolerance_seconds'))
)->delete())->hourly()->name('prune-integration-nonces');

// Week 16 automation (run with "php artisan schedule:work" in the lab, or a
// once-a-minute cron/Task Scheduler entry calling "php artisan schedule:run").
// Each job also has an overlap lock inside JobRunner.
Schedule::command('helpdesk:run-job dispatch-notifications --trigger=scheduled')
    ->everyMinute()->withoutOverlapping(10)->name('dispatch-notifications');

Schedule::command('helpdesk:run-job sla-scan --trigger=scheduled')
    ->everyFiveMinutes()->withoutOverlapping(10)->name('sla-scan');

Schedule::command('helpdesk:run-job daily-summary --trigger=scheduled')
    ->dailyAt(sprintf('%02d:00', config('helpdesk.summary.hour')))
    ->timezone(config('helpdesk.timezone'))
    ->name('daily-summary');
