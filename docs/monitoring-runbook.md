# Monitoring and Alert Runbook (from Week 16, part of the Week 17 handover)

Every signal below has an owner and a first action. A signal that nobody acts on is not monitoring.

## 1. Signals

| Signal | Where | Healthy | Alert when | Owner (role) |
|---|---|---|---|---|
| **Liveness** | `GET /api/v1/health/live` | `200 {"status":"alive"}` | not 200 for 3 checks in a row (1 min) | Lab/IT operator |
| **Readiness** | `GET /api/v1/health` | `200`, `status: ok`, `checks.database/cache: ok` | `503` + `status: degraded` | Lab/IT operator |
| Scheduler heartbeat | `/health` → `checks.scheduler` | `ok` (a job finished within 15 min) | `stale` | Lab/IT operator |
| Dead-letter notifications | `/health` → `checks.notifications`, `/ops/metrics` → `alerts` | `ok` | `attention` (≥ 1 dead letter) | Help desk supervisor |
| Latency | `/ops/metrics` → `http.p95_ms` (last 15 min, from `perf.log`) | ≤ 800 ms | > `P95_ALERT_MS` (800) | Lab/IT operator |
| Server error rate | `/ops/metrics` → `http.server_error_rate` | < 2% | > `ERROR_RATE_ALERT` (0.02) | Lab/IT operator |
| SLA breaches | `/ops/metrics` → `tickets.breached_open`; `sla.breached` log line | 0 | ≥ 1 | Help desk supervisor |
| Per-request timing | `Server-Timing: app;dur=…, db;dur=…` response header | n/a | n/a (diagnosis) | Developer |
| Correlation | `X-Correlation-Id` on every response, in `laravel.log`, `perf.log`, `ticket_events`, `notification_outbox` | n/a | n/a (diagnosis) | Developer |

**Liveness vs readiness.** Liveness touches no dependency, so a database outage never causes the platform to restart a healthy PHP process. Readiness fails only on *critical* dependencies (database, cache), so a load balancer stops sending users to an instance that cannot serve them. The scheduler and notification checks are *warnings*: users can still work, but an operator must act. They never take an instance out of rotation. Tests OPS-11 and OPS-12 prove this split.

## 2. Log files (storage/logs)

| File | Content | Retention |
|---|---|---|
| `laravel.log` | Structured application log: `ticket.*`, `outbox.*`, `notification.*`, `sla.*`, `job.*`, `health.*`. Secrets are redacted by `App\Logging\RedactSensitiveData` (Week 14). | Lab: single file. Deployment: `LOG_STACK=daily` with `LOG_DAILY_DAYS=14`. |
| `perf.log` | One JSON line per API request: `t, m, r` (route **template**), `s, ms, q, qms, mb, pid, cid`. No user ids, tokens, query strings, or bodies. | Rotates at 20 MB (one previous file kept) |
| `scheduler-*.out` | Output of `schedule:work` | Lab only |

## 3. Alert responses

| Alert | First action | If not resolved in 15 min |
|---|---|---|
| Readiness `degraded`, database `unavailable` | Check that the database file or service is running and that disk space is available. Users already see the safe 503 message with a reference id (Week 15). | Follow the recovery steps in `rollback-plan.md` (restore the latest backup) and inform the supervisor |
| Scheduler `stale` | Check that the `schedule:work` process or the Task Scheduler entry is running. Start it. The SLA scan catches up because alerts are idempotent. | Run `php artisan helpdesk:run-job sla-scan` and `dispatch-notifications` by hand |
| Notifications `attention` | Supervisor opens **Operations → Notifications needing review**, reads `dead_letter_reason` and `last_error_code`, fixes the cause (e.g. the relay or the address), then presses **Retry**, or **Dismiss** with a note after telling the person another way | Report a relay problem to IT |
| p95 > 800 ms | Look at `/ops/metrics → http.routes` for the slowest route and at `avg_db_queries`. Check CPU on the host. | If it follows a release, apply the rollback trigger in `rollback-plan.md` |
| Error rate > 2% | Search `laravel.log` for the `correlation_id` values from the failing responses | Roll back if the errors started with a release |
| SLA breach | The supervisor reassigns or follows up. The ticket list shows **Escalated**. | n/a |

## 4. How the alerts were verified

| Check | Evidence |
|---|---|
| Liveness/readiness split, degraded on database outage | PHPUnit OPS-11 and OPS-12; `evidence/06-failure-injection-week16.txt` |
| Dead letter raises a health warning and a metrics alert; manual retry clears it | `evidence/05-notification-failure.txt`, Flutter OT-03 to OT-05, screenshot `ui-03` |
| Scheduler heartbeat | `/health` shows `stale` before the scheduler starts and `ok` after (`evidence/03-perf-envA-dev-server.json`, `health_before` and `health_after`) |
| p95 alert threshold | `/ops/metrics` captured right after the peak and spike runs (`evidence/07-ops-metrics-after-peak-and-spike.json`) |

## 5. Not covered (limitations)

* No external uptime monitor or paging is set up. In the lab the supervisor sees the alerts in the app and the operator polls `/health`. A deployment needs an uptime checker, such as the university's monitoring or a free external checker, that calls `/health/live` and `/health` every minute.
* Metrics come from one instance's `perf.log`. With several servers, each instance reports only its own requests. OpenTelemetry with a central collector is the recommended next step.
