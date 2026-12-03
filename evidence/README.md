# Week 16 Evidence Index (Performance, Reliability and Deployment Evaluation)

Run date: 2 December 2026, Asia/Manila (JSON timestamps are UTC, 1 December 16:21 to 2 December 00:16).

* Environment: Windows 10 laptop (Ryzen 5 3500U, 7 GB RAM), PHP 8.4.14, SQLite 3.50, Node 24.12, Flutter 3.47.8, headless Microsoft Edge.
* Environment A: `php artisan serve` on :8016. Environment B: 4 PHP workers with OPcache behind `tools/lb.mjs` on :8026.
* Data: fictional seeded accounts only. Tokens are never written to the evidence (checked by `09`).

**Report: `Week16_Project16_IT_Help_Desk_Ticket_Router_Report.docx`**

## Numbered records

| File | What it shows |
|---|---|
| `01-phpunit-week16.txt` | 90/90 backend tests (72 from Weeks 14–15, 18 new: OPS-01..15, PERF-02/03/05) |
| `02-query-plan-perf01.txt` | PERF-01: query plan and timing with and without the `(requester_id, id)` index |
| `04-rollback-rehearsal.txt` | R0–R6: backup, deploy, code-only rollback, schema rollback, restore with checksum, roll forward |
| `05-notification-failure.txt` | Controlled failure: relay down (retry and recovery), permanent rejection (dead letter), supervisor retry |
| `06-failure-injection-week16.txt` | Database outage (readiness 503, liveness 200, safe 503), recovery, gateway timeout bounded at 11 s |
| `07-ops-metrics-after-peak-and-spike.json` | Server-side `/ops/metrics` after the envB-fix3 peak and spike runs |
| `08-flutter-tests.txt` | 24/24 Flutter tests (17 earlier + OT-01..07) |
| `09-secret-and-config-scan.txt` | No secrets outside `.env`, no tokens or password in the evidence, `perf.log` has no personal fields |

`03` is the performance run set below.

## Performance runs (`perf/`)

Each run label has: `-summary.txt` (table), `-results.json` (full: per-endpoint stats, 10 s series, CPU/memory), `-progress.txt`, `-perf.log` (server-side lines), `-integrity-before/after.json`, `-ops-metrics.json`, `-job-runs.json`, `-locked-count.txt`, and `-log-summary.txt` (redacted summary of `laravel.log`).

| Label | Code / environment |
|---|---|
| `envA` | Initial Week 16 code, environment A (it started from 6,018 tickets, after a smoke run) |
| `envB-before` | Same code, environment B |
| `envB-fix1` | + WAL/busy timeout (PERF-02a), dispatcher drain (PERF-03) |
| `envB-fix2` | + IMMEDIATE transactions (PERF-02b) |
| `envB-fix3` | + cooperative SLA scan (PERF-04), metrics read fix (DEF-W16-01); peak and spike |
| `envB-fix3-storm` | fix3 with the SLA breach storm triggered mid-peak (still failing: 3 × 5xx) |
| `envB-fix4-storm` | + alert cap (PERF-05), same storm: 0 errors |

## Screenshots (`screenshots/`)

| File | Content |
|---|---|
| `ui-01-supervisor-list-escalated-badge.jpg` | A breached ticket marked **Escalated** in the supervisor list |
| `ui-02-operations-readiness-metrics-jobs.jpg` | Operations screen: readiness, request metrics, job runs |
| `ui-03-operations-dead-letter-and-alert.jpg` | Dead-letter notifications and the alert banner |
| `ui-04-dead-letter-retried-by-supervisor.jpg` | After **Retry**: snackbar; the data stays visible while refreshing |
| `ui-05-manual-sla-scan-job-recorded.jpg` | Manual SLA scan recorded in the job list |
| `ui-06-narrow-375-operations.jpg` | Operations at 375 px width |
| `ui-07-operations-during-database-outage.jpg` | Live database outage: "Could not refresh", with the reference id and data age shown |
| `ui-08-operations-recovered.jpg` | After recovery. The error-rate alert reflects the injected outage requests. |
| `chart-01..03` | Peak p95 and throughput per run; error rates per run; breach storm before and after PERF-05 |
| `diagram-01-deployment-monitoring.jpg` | Deployment, automation, and monitoring view with trust boundaries and failure paths |
| `test-01..13` | The text records above rendered as terminal images |
