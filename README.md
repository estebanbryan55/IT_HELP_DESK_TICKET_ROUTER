# IT Help Desk Ticket Router (Project 16)

PFEBSIT 002 Integrative Programming and Technologies 2, Weeks 13–18 individual project.
Current milestone: **Week 16: Performance, Reliability and Deployment Evaluation**.

| Layer | Technology |
|---|---|
| Web client | Flutter Web (Flutter 3.47, Dart 3.13) in `frontend/` |
| Backend API | Laravel 13 (PHP 8.4) with Laravel Sanctum in `backend/` |
| Database | SQLite for the lab (WAL, IMMEDIATE transactions). MySQL/MariaDB is the deployment target. |
| Automation | Laravel scheduler: SLA scan, notification outbox dispatcher, daily summary |

> Prototype for coursework. It uses fictional data only and is **not production ready**. See `docs/readiness-recommendation.md`.

Week 16 starts from the Week 15 code (`../week15`, unchanged).

## What changed in Week 16

| Change | Why | Where |
|---|---|---|
| Week 13 automation re-added to the Laravel backend: SLA warning at 75%, breach escalation, reassignment from deactivated agents, transactional notification outbox with bounded retries (4, exponential backoff + jitter), dead letter with supervisor Retry/Dismiss, daily summary | It was lost in the Week 14 rewrite (tabletop finding T7) | `app/Services/{SlaMonitor,NotificationOutbox,RetryPolicy,SupportSummaryService,JobRunner}.php`, `routes/console.php` |
| Liveness `GET /health/live` separate from readiness `GET /health` (database, cache, scheduler heartbeat, dead letters, release label) | Topic 3 | `HealthController` |
| Per-request metrics: `Server-Timing` header and `storage/logs/perf.log`; `GET /ops/metrics` (p50/p95/p99, error rate, alerts) | Measurement and monitoring | `RecordRequestMetrics`, `App\Support\RequestMetrics`, `OpsController` |
| Supervisor **Operations** screen in Flutter | Owned, actionable alerts | `frontend/lib/screens/operations_screen.dart` |
| PERF-01 index `(requester_id, id)` | About 10× faster requester list query | migration `2026_11_24_000001_*` |
| PERF-02 SQLite WAL + busy timeout + **IMMEDIATE** transactions | "database is locked" at peak (3.5% errors) | `config/database.php` |
| PERF-03 dispatcher drains batches (up to 40 s per run) | Backlog of 2,193 notifications | `NotificationOutbox::dispatchDue` |
| PERF-04/05 cooperative SLA scan (chunks of 25, pause, max 200 alerts per run) | Alert storm blocked user writes (p95 10 s bucket) | `SlaMonitor` |
| DEF-W16-01, UX-W16-01 (metrics file read under load; screen blanked on refresh) | Found during evaluation | `RequestMetrics`, `operations_screen.dart` |
| Release procedure, rollback rehearsal, load tool, environment-B script | Topics 4 and 5 | `tools/` |

## Results

| Question | Environment A (`artisan serve`) | Environment B (staging-like, after fixes) |
|---|---|---|
| Ordinary hour, 10 users: p95 | 2,114 ms | 71 ms |
| Peak, 20 users: p95 / errors | 9,159 ms / 0% | **85–95 ms / 0%** |
| Spike, no think time: errors | 0% (but p95 10 s) | **0%**, p95 1.3 s |
| Throughput at peak | 2.4 req/s | about 19 req/s |
| Backend tests / Flutter tests | | **90/90 / 24/24** |
| Rollback (code-only / schema / restore) | | 10.6 s / 7.0 s / 3.8 s |

Details: `docs/performance-report.md`.

## Folder guide

| Path | Content |
|---|---|
| `backend/` | Laravel API (source, migrations, tests, `.env.example`) |
| `frontend/` | Flutter Web app (source, tests) |
| `tools/` | Load test, environment B, deploy, rollback rehearsal, failure scripts, evidence rendering, report builder |
| `docs/` | Week 16 documents (see below) |
| `evidence/` | Week 16 evidence and the **Week 16 report (.docx)**; index in `evidence/README.md` |

Week 16 documents in `docs/`: `workload-model.md`, `performance-report.md`, `monitoring-runbook.md`, `deployment-evaluation.md`, `rollback-plan.md`, `readiness-recommendation.md`, `week16-deployment-monitoring-diagram.svg`.

## Run locally (environment A, for development)

Double-click `RUN.bat`. It starts the API on **:8016**, the scheduler, and the web app on **:5016**.

Or run it manually:

```bash
cd backend
composer install
cp .env.example .env
php artisan key:generate
php artisan migrate:fresh --seed
php artisan serve --port=8016
```

In `.env`, set `REQUIRE_HTTPS=false` (local only), `FRONTEND_ORIGINS=http://localhost:5016`, `INTEGRATION_HMAC_KEYS=gw-2026b:<64 hex chars>`, and `GATEWAY_KEY_ID=gw-2026b`.

```bash
php artisan schedule:work
```

```bash
cd frontend
flutter pub get
flutter run -d chrome --web-port 5016 --dart-define=API_BASE_URL=http://127.0.0.1:8016/api/v1
```

Demo accounts (password `Demo-Pass-2026!`, lab only): `student@example.test`, `employee@example.test`, `agent.network@example.test`, `agent.hardware@example.test`, `agent.accounts@example.test`, `supervisor@example.test` (Operations icon in the top bar).

## Environment B (staging-like) and the measurements

```bash
bash tools/env-b.sh start 4
```

```bash
bash tools/perf-run.sh myrun http://127.0.0.1:8026/api/v1
```

```bash
bash tools/env-b.sh stop
```

`perf-run.sh` resets the lab database to the same starting state, adding 6,000 fictional tickets and 16 load users. Stop environment B before running the tests: its cached configuration would otherwise be used.

## Reproduce the other Week 16 evidence

```bash
cd backend && php artisan test
```

```bash
cd frontend && flutter test
```

```bash
php tools/query-plan.php
```

```bash
bash tools/rollback-rehearsal.sh
```

```bash
bash tools/notification-failure.sh
```

```bash
bash tools/failure-injection.sh "my run"
```

```bash
bash tools/secret-scan.sh
```

```bash
python tools/build-week16-report.py
```

The rollback rehearsal copies the Week 15 release into `backend/storage/rehearsal/` and only reads `../week15`. The failure-injection script expects the API on :8016.

## Known limitations

All measurements come from one laptop (Ryzen 5 3500U), and each run was done once. There was no endurance test. SQLite was used, not the MySQL target. No real-user UAT yet (that is Week 17). See `docs/performance-report.md` §8 and `docs/readiness-recommendation.md`.
