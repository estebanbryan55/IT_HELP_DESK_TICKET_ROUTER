<?php

/*
 * Week 16: operational settings for the automation jobs, notifications, and
 * monitoring. Nothing secret lives here; every value can be overridden per
 * environment through .env so dev, staging, and production stay separate.
 */
return [

    // Release label shown by /health so a deploy or rollback can be confirmed.
    'release' => env('APP_RELEASE', 'dev'),

    // Local time zone of the partner office (used for the daily summary).
    'timezone' => env('HELPDESK_TIMEZONE', 'Asia/Manila'),

    'sla' => [
        // Share of the SLA window after which the assigned agent is warned.
        'warning_ratio' => (float) env('SLA_WARNING_RATIO', 0.75),
        // Week 16 PERF-04: pause between chunks of 100 tickets so user requests can write.
        'yield_ms' => (int) env('SLA_SCAN_YIELD_MS', 25),
        // Week 16 PERF-05: new warnings/breaches raised per scan; the rest wait for the next run.
        'max_alerts_per_run' => (int) env('SLA_MAX_ALERTS_PER_RUN', 200),
    ],

    'notifications' => [
        // "log" writes the minimised message to the log (lab default).
        // "http" posts it to NOTIFY_GATEWAY_URL (a mail/SMS relay).
        'driver' => env('NOTIFY_DRIVER', 'log'),
        'gateway_url' => env('NOTIFY_GATEWAY_URL'),
        'timeout_seconds' => (int) env('NOTIFY_TIMEOUT_SECONDS', 3),
        // Bounded retry policy: attempts, then exponential backoff with jitter.
        'max_attempts' => (int) env('NOTIFY_MAX_ATTEMPTS', 4),
        'base_delay_ms' => (int) env('NOTIFY_BASE_DELAY_MS', 30000),
        'max_delay_ms' => (int) env('NOTIFY_MAX_DELAY_MS', 600000),
        'batch_size' => 25,
        // Week 16 PERF-03: keep sending batches for up to this many seconds per run.
        'dispatch_budget_seconds' => (int) env('NOTIFY_DISPATCH_BUDGET_SECONDS', 40),
        // A message stuck in "sending" longer than this is treated as interrupted and retried.
        'lease_seconds' => 120,
    ],

    'summary' => [
        'hour' => (int) env('SUMMARY_HOUR', 17),
    ],

    'monitoring' => [
        // Per-request timing lines (JSON) are written to storage/logs/perf.log.
        'request_metrics' => (bool) env('REQUEST_METRICS', true),
        // Window used by GET /ops/metrics.
        'window_minutes' => (int) env('METRICS_WINDOW_MINUTES', 15),
        // Alert thresholds reported by /ops/metrics (see docs/monitoring-runbook.md).
        'p95_alert_ms' => (int) env('P95_ALERT_MS', 800),
        'error_rate_alert' => (float) env('ERROR_RATE_ALERT', 0.02),
        // The scheduler is considered stale when no job ran for this long.
        'scheduler_stale_minutes' => (int) env('SCHEDULER_STALE_MINUTES', 15),
    ],

];
