"""Builds evidence/Week16_Project16_IT_Help_Desk_Ticket_Router_Report.docx
from the Week 16 evidence (numbers are read from evidence/perf/*-results.json).

    python tools/build-week16-report.py
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from report_lib import Report  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
EV = ROOT / 'evidence'
SS = EV / 'screenshots'
OUT = EV / 'Week16_Project16_IT_Help_Desk_Ticket_Router_Report.docx'


def run(label):
    return json.loads((EV / 'perf' / f'{label}-results.json').read_text(encoding='utf8'))


def row(label, name, model):
    r = next((x for x in run(label)['results'] if x['model'] == model), None)
    if not r:
        return None
    o = r['overall']
    fmt = lambda v: f'{v:,.0f}' if isinstance(v, (int, float)) and v >= 100 else f'{v}'
    return [name, model, f"{o['requests']:,}", o['throughput_rps'], fmt(o['p50_ms']), fmt(o['p95_ms']), fmt(o['p99_ms']),
            fmt(o['max_ms']), o['status_5xx'], f"{o['error_rate'] * 100:.2f}", r['resources']['php_cpu_avg_pct_of_one_core']]


rpt = Report('PFEBSIT 002 · Project 16 IT Help Desk Ticket Router · Week 16')
rpt.cover([
    ('PFEBSIT 002 Integrative Programming and Technologies 2', 12, False),
    ('Week 16: Performance, Reliability and Deployment Evaluation', 22, True),
    ('Course evaluation milestone: controlled deployment evaluation', 12, False),
    ('Project 16: IT Help Desk Ticket Router', 16, True),
    ('Flutter Web client with a Laravel 13 backend API', 11, False),
    ('', 11, False),
    ('Student: ______________________   ID: ____________   Section: ________', 11, False),
    ('University of La Salette, Inc. · College of Information Technology · 2 December 2026', 10, False),
])

# 1 ------------------------------------------------------------------------------------------
rpt.h1('1. Week 16 Scope and Bounded Workflow')
rpt.p('Weeks 13–15 built, secured and tested the help desk ticket router. Week 16 answers a different question: can the partner office configure, run, monitor, recover and maintain it safely? The answer must come from controlled measurements, not from a claim that the system "works". This report contains a workload model, measurements in two environments, monitoring checks, one controlled failure, a rehearsed rollback, and a **conditional** readiness recommendation.')
rpt.h2('1.1 Workflow under evaluation')
rpt.bullets([
    'A requester submits a ticket. **Rule-based routing** assigns it to the least-loaded specialist agent, and a notification is queued in the same transaction (transactional outbox).',
    'The agent works the ticket (assigned → in progress → resolved). The requester confirms (closed) or reopens it.',
    'Every 5 minutes the **SLA monitor** warns the agent at 75% of the SLA window, **escalates** breaches to the supervisor, and **reassigns** tickets of deactivated agents.',
    'Every minute the **dispatcher** delivers notifications with **bounded retries** (4 attempts, exponential backoff with jitter). Permanent failures go to a **dead letter** for the supervisor (manual handling).',
    'The supervisor watches readiness, metrics, jobs and dead letters on the new **Operations** screen. A daily summary is generated at 17:00 (Asia/Manila).',
])
rpt.h2('1.2 Environment and data')
rpt.bullets([
    'Windows 10 lab laptop (Ryzen 5 3500U, 4 cores/8 threads, 7 GB RAM); PHP 8.4.14; SQLite 3.50; Node 24.12; Flutter 3.47.8; headless Microsoft Edge.',
    'Environment A: `php artisan serve` on :8016. Environment B (staging-like): 4 PHP workers with OPcache and cached configuration behind a round-robin proxy on :8026. Web app on :5016.',
    'Fictional data only: 6 seeded accounts, 16 load-test requesters (`load.r01..16@example.test`), and 6,000 generated historic tickets. No production endpoints, credentials or personal data. Tokens never appear in the evidence (scan section 7).',
])
rpt.h2('1.3 Explicit non-goals')
rpt.bullets([
    'Production deployment, real TLS certificates and the MySQL/MariaDB target (recorded as limitations and pilot conditions).',
    'Endurance (multi-hour) testing and capacity above 20 concurrent users.',
    'UAT with stakeholders and OpenAPI completion (Week 17).',
])
rpt.h2('1.4 Scope correction: automation restored')
rpt.p('The tabletop review (section 10) found that the Week 13 automation (SLA aging alerts, reassignment, failed-notification recovery, support summaries) was **missing** from the Laravel backend after the Week 14 rewrite. A readiness evaluation without the automation would evaluate the wrong system, so it was re-implemented first and covered by 15 new tests (OPS-01..15).')

# 2 ------------------------------------------------------------------------------------------
rpt.h1('2. Performance Questions and Workload Models (Topic 1)')
rpt.p('The questions, models and success thresholds were written **before** measuring (`docs/workload-model.md`). The partner context is about 300 requesters, 3 agents and 1 supervisor. An ordinary hour has up to 10 people active at once. A peak (campus Wi-Fi/LMS outage or an enrollment deadline) has about 20 people active, with twice the ticket submissions.')
rpt.table(['Model', 'Question', 'VUs (req/agent/sup)', 'Think time', 'Measured', 'Threshold'], [
    ['baseline', 'Unloaded cost per endpoint', '1/0/0', '1 s', '30 s', 'p95 ≤ 300 ms'],
    ['ordinary', 'A normal office hour', '7/2/1', '2–6 s', '180 s (+20 s warm-up)', 'p95 ≤ 500 ms, errors < 1%'],
    ['peak', 'Deadline/outage morning, 2× submissions', '16/3/1', '0.5–1.5 s', '180 s (+20 s warm-up)', 'p95 ≤ 1,000 ms, errors < 2%'],
    ['spike', 'Burst with no think time', '16/3/1', '0', '45 s', 'fail safely, no data damage, /health 200 after'],
    ['endurance', 'Degradation over hours', 'n/a', 'n/a', 'not run', 'limitation'],
], widths=[2, 4.2, 2.8, 2, 3, 3.6])
rpt.p('Request mix: requesters mostly list their own tickets, open one, filter, and submit tickets (15% ordinary, 30% peak) with an `Idempotency-Key`. Agents list, view and transition. The supervisor lists all tickets, reads `/ops/metrics` and polls `/health`. The rate limiter stays on: logins are spaced 3.2 s apart (20 per minute per IP), and 429 responses would be reported, not hidden. The scheduler runs during the tests so that background jobs compete with users.')
rpt.h2('ADR-W16-01: Custom Node load driver instead of k6/JMeter')
rpt.table(['Option', 'For', 'Against', 'Decision'], [
    ['`tools/load-test.mjs` (Node, no dependencies)', 'Role-aware mix, idempotency keys, token lifecycle, php CPU/memory sampling, same Node as Week 15 tools', 'Not an industry tool; a reviewer must read it', '**Selected**'],
    ['k6 / JMeter', 'Standard, rich reports', 'Extra installs; the same scenario needs more scripting', 'Later, in CI'],
    ['Postman runner', 'Already used', 'Sequential, so it cannot create concurrency', 'Rejected for load'],
], widths=[4.2, 5, 4.5, 2])

# 3 ------------------------------------------------------------------------------------------
rpt.h1('3. Measurement and Result Interpretation (Topic 2)')
rpt.p('Every B run starts from the **same reset state** (`tools/perf-run.sh`). Latency is measured at the client, and percentiles use nearest rank. Each run records 10-second time series, per-endpoint statistics, php CPU/memory, the server-side `perf.log`, job runs, and integrity snapshots before and after (`evidence/perf/`).')
rows = [r for r in [
    row('envA', 'A initial', 'baseline'), row('envA', 'A initial', 'ordinary'), row('envA', 'A initial', 'peak'), row('envA', 'A initial', 'spike'),
    row('envB-before', 'B initial', 'baseline'), row('envB-before', 'B initial', 'ordinary'), row('envB-before', 'B initial', 'peak'), row('envB-before', 'B initial', 'spike'),
    row('envB-fix1', 'B fix 1', 'peak'), row('envB-fix1', 'B fix 1', 'spike'),
    row('envB-fix2', 'B fix 2', 'ordinary'), row('envB-fix2', 'B fix 2', 'peak'), row('envB-fix2', 'B fix 2', 'spike'),
    row('envB-fix3', 'B fix 3', 'peak'), row('envB-fix3', 'B fix 3', 'spike'),
    row('envB-fix3-storm', 'B fix 3 + storm', 'peak'), row('envB-fix4-storm', 'B fix 4 + storm', 'peak'),
] if r]
rpt.table(['Run', 'Model', 'Req', 'req/s', 'p50', 'p95', 'p99', 'max', '5xx', 'err %', 'CPU %'], rows,
          widths=[2.6, 1.6, 1.3, 1.2, 1.3, 1.3, 1.3, 1.4, 1, 1.2, 1.2], size=8)
rpt.p('Latency in ms. "err %" counts 5xx plus network errors and timeouts. CPU is php processes as % of one core. No run produced a 429 (peak VUs averaged about 56 req/min against the 120/min limit).', italic=True, size=9)
rpt.image(SS / 'chart-01-peak-latency-throughput.jpg', 'Figure 1. Peak model: p95 latency and throughput per run (evidence/perf/*-results.json).', 15.5)
rpt.image(SS / 'chart-02-error-rates.jpg', 'Figure 2. Server error rate per run, peak and spike models.', 15.5)
rpt.h2('3.1 Findings (observation → interpretation → action)')
rpt.table(['ID', 'Observation', 'Interpretation', 'Action and re-test'], [
    ['PERF-00', 'A: about 400 ms per request even when idle; peak p95 9.2 s at 2.4 req/s; CPU about 1 core', 'Framework boot without an opcode cache on a single process; latency is queueing time', 'Deployment setting, not code: B (OPcache, caches, 4 workers) gives p95 85–146 ms at about 19 req/s'],
    ['PERF-02', 'B initial: 3.5% 5xx at peak (9% of POST /tickets), 25.5% in spike; "database is locked"', 'SQLite writers collide once CPU is no longer the bottleneck', 'Fix 1 (WAL + busy timeout) did **not** help (3.37%). Log: locked `update "cache"` and `insert into "tickets"` in deferred read-then-write transactions, which get BUSY immediately. Fix 2: IMMEDIATE transactions, giving 0.06%.'],
    ['PERF-03', '2,193 notifications pending after the B run; 25 sent per minute', 'Dispatcher capacity below the peak arrival rate; alerts would be minutes late', 'Drain batches for up to 40 s per run: up to 3,426 messages per run (fix 1 onwards)'],
    ['PERF-04', 'Fix 2: requests waited up to 5.8 s, 1 × 503 while the SLA scan wrote about 1,700 breaches', 'Every authenticated request writes (token last_used_at, rate-limit counter), so the job starves users', 'Commit per chunk + pause. Re-test with the storm placed mid-peak: still 3 × 5xx and a 10 s bucket.'],
    ['PERF-05', 'First-run alert storm still blocks writes', 'The burst size is the problem, not the chunking', 'Chunks of 25, max 200 new alerts per run (rest 5 minutes later): 0 errors, worst bucket 609 ms'],
    ['PERF-01', 'Requester list query: temp B-tree sort', 'Grows with history', '`(requester_id, id)` index: 0.868 ms to 0.085 ms (about 10×)'],
    ['DEF-W16-01', '`/ops/metrics` 500 under load', 'Windows blocks reads during the append lock on perf.log', 'Shared-lock read, never fail on the metrics file: 0 × 5xx in fix 3'],
], widths=[1.6, 4.3, 4.6, 5.5], size=8.5)
rpt.image(SS / 'chart-03-breach-storm-before-after.jpg', 'Figure 3. Breach storm during the measured peak window: PERF-04 alone (top) and with PERF-05 (bottom).', 15.5)
rpt.p('**Why the failed fix stays in the record.** Fix 1 was a reasonable hypothesis (wait for locks instead of failing), but the re-test disproved it. Only the log analysis showed the actual mechanism, a lock upgrade inside deferred transactions. Fix 3 likewise looked clean until the storm was placed deliberately in the measured window. Absence of failure in one run is not proof (Topic 2).')
rpt.h2('3.2 Data integrity under load')
rpt.p('Every run ended with 0 duplicate ticket references and 0 duplicate idempotency keys, with `/health` 200 (integrity snapshots in `evidence/perf/*-integrity-after.json`). The Week 15 idempotency design held at up to about 60 req/s during the spike.')

# 4 ------------------------------------------------------------------------------------------
rpt.h1('4. Reliability, Health and Monitoring (Topic 3)')
rpt.p('**Liveness** (`/health/live`) touches no dependency, so a database outage never makes a platform restart a healthy process. **Readiness** (`/health`) fails only on critical dependencies (database, cache), so a load balancer stops routing to an instance that cannot serve users. The scheduler heartbeat and dead letters are **warnings**: users can still work, but an operator must act.')
rpt.table(['Signal', 'Healthy', 'Alert', 'Owner', 'First action'], [
    ['/health/live', '200 alive', 'not 200 for 1 min', 'Lab/IT operator', 'restart PHP service'],
    ['/health readiness', '200 ok', '503 degraded', 'Lab/IT operator', 'check DB/disk; users see the safe 503 with a reference id'],
    ['checks.scheduler', 'ok', 'stale (> 15 min)', 'Lab/IT operator', 'start the scheduler; jobs catch up (idempotent)'],
    ['checks.notifications', 'ok', 'attention', 'Supervisor', 'Operations → Retry after fixing, or Dismiss with a note'],
    ['/ops/metrics p95', '≤ 800 ms', '> 800 ms', 'Lab/IT operator', 'slowest route; after a release, apply the rollback trigger'],
    ['/ops/metrics error rate', '< 2%', '≥ 2%', 'Lab/IT operator', 'search correlation ids in laravel.log'],
    ['SLA breaches', '0', '≥ 1', 'Supervisor', 'ticket marked Escalated; follow up'],
], widths=[3.2, 2, 2.6, 2.6, 5.6], size=8.5)
rpt.p('Every response carries `X-Correlation-Id` and `Server-Timing: app;dur=…, db;dur=…`. The same id appears in `laravel.log`, `perf.log`, ticket events and outbox rows. `perf.log` stores only route templates, status, timing and query counts: no user ids, tokens or query strings (scan section 8).')
rpt.image(SS / 'diagram-01-deployment-monitoring.jpg', 'Figure 4. Deployment, automation and monitoring view: trust boundaries, data stores, operator signals and tested failure paths.', 16.5)
rpt.image(SS / 'test-05-failure-injection.jpg', 'Figure 5. Database outage: readiness 503 degraded, liveness 200, safe 503 with correlation id; recovery; gateway timeout bounded (evidence 06).', 15)

# 5 ------------------------------------------------------------------------------------------
rpt.h1('5. Deployment Configuration and Environment Separation (Topic 4)')
rpt.table(['Setting', 'A: development', 'B: staging-like', 'Production target'], [
    ['Entry point', 'php artisan serve', 'lb.mjs → 4 × php -S', 'nginx (TLS) → php-fpm'],
    ['OPcache / caches', 'off / none', 'on / config+route+event', 'on / built by deploy.sh'],
    ['APP_ENV / LOG_LEVEL', 'local / info', 'staging / warning', 'production / warning (daily)'],
    ['REQUIRE_HTTPS', 'false (localhost)', 'false (localhost)', '**true**'],
    ['Database', 'SQLite file', 'same file', 'MySQL/MariaDB with backups'],
    ['Scheduler', 'schedule:work', 'schedule:work', 'cron schedule:run'],
    ['Notifications', 'log', 'log', 'http → approved relay'],
    ['Secrets', 'backend/.env (git-ignored)', 'same', 'host secret store'],
], widths=[3.4, 3.8, 4, 4.8], size=8.5)
rpt.p('The same code, data and secrets were used in A and B, so the 100× latency difference comes from configuration alone. The email-gateway HMAC key was **rotated** to `gw-2026b` for Week 16 through `.env` only. `.env.example` documents every new key with safe values.')
rpt.h2('5.1 Repeatable release procedure (`tools/deploy.sh`)')
rpt.numbered([
    '**Preflight:** clear old caches, secret/config scan, backend tests.',
    '**Backup:** copy the database file and record a short checksum in `storage/logs/deploy.log`.',
    '**Maintenance mode:** `php artisan down --retry=30`.',
    '**Migrate:** `migrate --force` (additive migrations only). On failure: `migrate:rollback --step=<new>` and `up`.',
    '**Build:** set `APP_RELEASE`, build the config/route/event caches.',
    '**Up:** `php artisan up`.',
    '**Verify:** `/health` must be 200 **and** report the new release label, otherwise roll back automatically.',
])
rpt.p('ADR-W16-02: the release label appears in `/health`, so an operator can confirm which release is live after a deploy or rollback. It is a date label, not a framework version, so it does not help an attacker fingerprint the stack.', italic=True)

# 6 ------------------------------------------------------------------------------------------
rpt.h1('6. Rollback, Recovery and Readiness Decision (Topic 5)')
rpt.p('Rollback triggers were decided before the release: health or release check fails after deploy; p95 > 800 ms for 10 minutes; error rate > 2% for 5 minutes; a core workflow step fails; the integrity check differs. The Week 16 migration is **additive** (nullable columns, new tables, one index), so the Week 15 code still runs on the new schema.')
rpt.table(['Step', 'Action', 'Result', 'Time'], [
    ['R0', 'Copy of the Week 15 DB served by a copy of the Week 15 code', 'health 200, 3 tickets', ''],
    ['R1', 'Backup + checksum', 'saved', '0.2 s'],
    ['R2', 'Deploy Week 16: migrate, start, smoke test', 'health 200 release w16; login, list, submit 201', '7.9 s'],
    ['R3', 'Code-only rollback (Week 15 code on migrated schema)', 'health 200; login, list, submit 201', '10.6 s'],
    ['R4', 'Schema rollback (`migrate:rollback --step=1`) + Week 15 code', 'health 200; tickets kept; submit 201', '7.0 s'],
    ['R5', 'Restore the R1 backup', 'checksum matches; fingerprint equals R0; R2–R4 writes lost (RPO)', '3.8 s'],
    ['R6', 'Roll forward to Week 16', 'health 200 release w16; submit 201', '6.8 s'],
], widths=[1.2, 6, 6.6, 1.8], size=8.5)
rpt.p('The rehearsal works on copies only: the Week 15 release is copied into `backend/storage/rehearsal/` and the `week15` folder is only read.', italic=True, size=9)
rpt.image(SS / 'test-03-rollback-rehearsal.jpg', 'Figure 6. Rollback rehearsal output (evidence 04).', 14)
rpt.h2('6.1 Conditional readiness recommendation')
rpt.p('**Conditionally ready for a supervised pilot** with one office (≤ 20 people at a time), only on environment-B settings with HTTPS, and only when these conditions hold: the scheduler runs as a service; an external uptime checker is in place; daily backups have one tested restore; the `http` notification driver is used only with an approved relay; the supervisor reviews dead letters daily. **Not ready for production or campus-wide use.** The full record with the decision table and the acceptance signature line is `docs/readiness-recommendation.md`.')

# 7 ------------------------------------------------------------------------------------------
rpt.h1('7. Controlled Failure: Notification Relay (Hands-on Part 3)')
rpt.p('A mock relay was switched between ok (202), down (503) and reject (422). The test ran on a copy of the lab database with short retry delays. The predictions were written before running.')
rpt.table(['Step', 'Predicted', 'Actual (evidence 05)', 'Held?'], [
    ['N1 relay 503', 'ticket 201; retrying; /health 200', 'ticket 201; 2 messages retrying after attempts 1–2 (≈2 s, ≈3.3 s backoff with jitter); health 200', 'yes'],
    ['N2 relay recovers', 'sent on next dispatch', 'notification.sent_after_retry at attempt 3; same Idempotency-Key at the relay', 'yes'],
    ['N3 relay 422', 'no retry; dead letter; warning; alert', 'dead_letter after 1 attempt (http_422, permanent_rejection); health attention; metrics alert', 'yes'],
    ['N4 supervisor Retry', 'sent; warning clears', 'pending, then sent; health ok', 'yes'],
], widths=[2.6, 4, 7.5, 1.4], size=8.5)
rpt.image(SS / 'test-04-notification-failure.jpg', 'Figure 7. Controlled notification relay failure (evidence 05).', 14)

# 8 ------------------------------------------------------------------------------------------
rpt.h1('8. Flutter Web Application Evidence')
rpt.p('The real release build (`flutter build web`) against the real API, driven in headless Edge (`tools/capture-screens.mjs`). The Operations entry is shown to supervisors only (Flutter test OT-06).')
for f, cap in [
    ('ui-01-supervisor-list-escalated-badge.jpg', 'Figure 8. Supervisor list: the breached ticket is marked Escalated by the SLA monitor.'),
    ('ui-02-operations-readiness-metrics-jobs.jpg', 'Figure 9. Operations: readiness, release, request metrics, job runs, dead letters.'),
    ('ui-04-dead-letter-retried-by-supervisor.jpg', 'Figure 10. After Retry: the data stays visible while refreshing (UX-W16-01 fix).'),
    ('ui-07-operations-during-database-outage.jpg', 'Figure 11. Live database outage: "Could not refresh" with reference id and data age; the last data stays visible.'),
]:
    rpt.image(SS / f, cap, 14.5)
rpt.image(SS / 'ui-06-narrow-375-operations.jpg', 'Figure 12. Operations at 375 px browser width: cards stack, no overflow.', 5.5)
rpt.p('UX-W16-01 was found in this screenshot review: the first version replaced the whole screen with a spinner after every action and after a failed refresh. It now keeps the last data, shows a thin progress bar, and shows a "Could not refresh" banner with the data age and Try again (Flutter test OT-07).')

# 9 ------------------------------------------------------------------------------------------
rpt.h1('9. Activity 1: Two Workload Models and What They Prove')
rpt.table(['', 'Ordinary office hour', 'Peak deadline/outage morning'], [
    ['Users at once', '10 (7 requesters, 2 agents, 1 supervisor)', '20 (16, 3, 1)'],
    ['Think time / submissions', '2–6 s / 15% of requester actions', '0.5–1.5 s / 30%'],
    ['Threshold', 'p95 ≤ 500 ms, errors < 1%', 'p95 ≤ 1,000 ms, errors < 2%'],
    ['Result in B (final)', 'p95 71 ms, 1 error (before PERF-04/05)', 'p95 85–95 ms, 0 errors'],
    ['Can prove', 'a normal hour is comfortable on these settings', 'queueing, lock contention and job interference at 20 users are handled'],
    ['Cannot prove', 'real network/TLS latency; real user behaviour', 'capacity above 20 users; MySQL behaviour; multi-hour stability'],
    ['Assumptions', '300 requesters, about 40 tickets/day', 'outage doubles submissions within one hour'],
    ['Authorised to accept', 'Help desk supervisor', 'Help desk supervisor'],
], widths=[3.4, 6, 6.4], size=8.5)
rpt.p('**Alternative evaluation approaches compared:** (a) a single-user demo, which is quick but proves nothing about concurrency; (b) the selected scripted multi-role workload in two environments, which is repeatable and comparable but runs on one laptop; (c) a load test on cloud infrastructure, which is realistic but costs money and is outside the approved lab scope. Option (b) was chosen. Its main risk, shared CPU, is stated with every result.')

# 10 -----------------------------------------------------------------------------------------
rpt.h1('10. Activity 2: Tabletop Review of the Incomplete Release Package')
rpt.p('The package under review was the Week 15 folder plus a code zip. Each finding is tied to evidence and the change made (`docs/deployment-evaluation.md`).')
rpt.table(['#', 'Finding', 'Class', 'Action'], [
    ['T1', 'No release procedure', 'Blocker', 'tools/deploy.sh (7 steps, auto rollback)'],
    ['T2', 'No backup before migrations', 'Blocker', 'deploy step 2; rehearsal R1/R5'],
    ['T3', 'Rollback never tried', 'Blocker', 'rollback-rehearsal.sh, evidence 04'],
    ['T4', 'Demos on the dev server', 'Blocker for shared use', 'Env B settings; measured 100× difference'],
    ['T5', 'Readiness only, no liveness', 'Conditional', '/health/live; OPS-11/12'],
    ['T6', 'No metrics', 'Conditional', 'perf.log, Server-Timing, /ops/metrics, Operations screen'],
    ['T7', 'Week 13 automation missing', 'Blocker (scope)', 're-implemented, OPS-01..15'],
    ['T8', 'SQLite default journal under concurrency', 'Conditional', 'PERF-02 fixes; MySQL for production'],
    ['T9', 'Release not identifiable', 'Minor', 'APP_RELEASE in /health'],
    ['T10', 'LOG_LEVEL=debug in lab .env', 'Minor', 'info (lab), warning (staging)'],
    ['T11', 'Same HMAC key across releases', 'Minor', 'rotated to gw-2026b'],
    ['T12', 'MySQL target never tested', 'Conditional, **open**', 'first maintainer task'],
], widths=[1, 6, 3.4, 5.6], size=8.5)
rpt.h2('Prioritised improvement plan')
rpt.table(['Priority', 'Item', 'Effort', 'Risk if skipped'], [
    ['1', 'php-fpm + nginx + OPcache + HTTPS', '1 day', 'unusable at peak (measured)'],
    ['2', 'MySQL/MariaDB with daily backups and a tested restore', '1–2 days', 'locking and backup gaps'],
    ['3', 'External uptime monitor with an owner rota', '0.5 day', 'outages noticed by users'],
    ['4', 'deploy.sh from CI after tests', '1 day', 'undocumented manual changes'],
    ['5', 'Endurance test and k6 in CI', '1 day', 'slow leaks unknown'],
], widths=[1.6, 7, 2, 5.4], size=8.5)

# 11 -----------------------------------------------------------------------------------------
rpt.h1('11. Residual-Risk Register')
rpt.table(['Risk', 'Likelihood', 'Impact', 'Mitigation / owner'], [
    ['SQLite single writer above 20 users', 'Medium', 'slow/failed writes', 'MySQL migration; re-run workload / developer'],
    ['Long-run degradation (no endurance test)', 'Unknown', 'slow leaks, log growth', '4–8 h soak; daily log rotation / operator'],
    ['Measurements on one laptop, one trial per run', 'n/a', 'indicative numbers only', 'repeat on the pilot server / developer'],
    ['Spike p95 > 1 s', 'Low', 'slow but correct', 'more workers; capacity plan / operator'],
    ['Every request writes (token last_used_at)', 'Medium', 'write load grows with users', 'consider batching last_used_at; measure / developer'],
    ['About 16 DB queries per list request (server-side average)', 'Medium', 'CPU per request', 'profile auth + rate limiter + pagination count / developer'],
    ['Dead letters ignored', 'Medium', 'requester never informed', 'daily supervisor review; health warning / supervisor'],
    ['No real-user UAT yet', 'n/a', 'usability unknown', 'Week 17 UAT'],
], widths=[5.6, 2, 3.4, 5], size=8.5)

# 12 -----------------------------------------------------------------------------------------
rpt.h1('12. Limitations and Next Improvement')
rpt.bullets([
    'The tool, proxy, PHP and database share one laptop CPU; client and server share a machine (no network/TLS cost). Each run was done once, so differences under about 20% are not significant.',
    'No endurance run; 20 VUs is the largest model.',
    'The PERF-02 fixes are SQLite-specific. MySQL/MariaDB uses row locks and must be re-measured.',
    '`lb.mjs` stands in for nginx; its overhead is included in B.',
    'Monitoring is in-app only; no external paging yet.',
])
rpt.p('**Next improvement:** re-run the same workload against MySQL on the pilot server with php-fpm. Add a 4-hour endurance run that records memory, `perf.log` size and token-table growth.')

# 13 -----------------------------------------------------------------------------------------
rpt.h1('13. Reflection')
rpt.p('*To be completed by the student in their own words. Draft prompts and notes below are based on the evidence.*', italic=True)
rpt.bullets([
    '**Greatest effect on reliability:** IMMEDIATE transactions (PERF-02b). The first, more obvious fix (WAL + busy timeout) was disproved by the re-test; only reading the failing SQL in the log showed the deferred-transaction lock upgrade.',
    '**Hardest failure to reproduce:** the alert storm under load. It appeared by chance in one run and was missed by luck in the next, until the storm was triggered deliberately in the measured window. Better test design: control background jobs explicitly instead of relying on the scheduler clock.',
    '**What I can explain and modify independently:** e.g. `app/Services/NotificationOutbox.php` (drain loop, one attempt per run, retry/dead-letter decisions) and `tools/load-test.mjs`.',
    '**What a maintainer should verify next:** MySQL behaviour and endurance. Both are outside the current evidence because they need the pilot server.',
])

# 14 -----------------------------------------------------------------------------------------
rpt.h1('14. References')
rpt.bullets([
    'Google. (2016). Site Reliability Engineering. https://sre.google/sre-book/table-of-contents/',
    'Microsoft. (2026). Azure Architecture Center: health endpoint monitoring, retry pattern. https://learn.microsoft.com/azure/architecture/',
    'OpenTelemetry Authors. (2026). OpenTelemetry documentation. https://opentelemetry.io/docs/',
    'SQLite. (2025). Write-Ahead Logging; BEGIN TRANSACTION (DEFERRED/IMMEDIATE); busy timeout. https://www.sqlite.org/wal.html, https://www.sqlite.org/lang_transaction.html',
    'Laravel. (2026). Laravel 13 documentation: Deployment, Task Scheduling, Database. https://laravel.com/docs',
    'Shukla, A. (2025). Exploring the integration of APIs in microservices for scalable application development. JRTCSE, 13(1), 23–30.',
    'AI assistance acknowledgement: code, scripts and drafts were prepared with an AI coding assistant (Claude) under the student\'s direction. All measurements were run and recorded on the lab machine.',
])

# Appendix ---------------------------------------------------------------------------------
rpt.h1('Appendix A. Evidence Index and Reproduction')
rpt.table(['File', 'Content'], [
    ['01-phpunit-week16.txt', '90/90 backend tests'],
    ['02-query-plan-perf01.txt', 'PERF-01 query plan and timing'],
    ['perf/ (03)', 'all load runs: summary, results JSON, perf.log, integrity, jobs, log summaries'],
    ['04-rollback-rehearsal.txt', 'R0–R6 rehearsal'],
    ['05-notification-failure.txt', 'controlled relay failure'],
    ['06-failure-injection-week16.txt', 'database outage, recovery, gateway timeout'],
    ['07-ops-metrics-after-peak-and-spike.json', 'server-side metrics'],
    ['08-flutter-tests.txt', '24/24 Flutter tests'],
    ['09-secret-and-config-scan.txt', 'secrets, tokens, perf.log fields'],
    ['screenshots/', 'UI, charts, diagram, rendered test output'],
], widths=[6, 10])
rpt.code('''cd backend && php artisan test                         # stop environment B first
cd frontend && flutter test
bash tools/env-b.sh start 4
bash tools/perf-run.sh myrun http://127.0.0.1:8026/api/v1
TRIGGER_SLA_AT=115 bash tools/perf-run.sh storm http://127.0.0.1:8026/api/v1 peak
bash tools/env-b.sh stop
bash tools/rollback-rehearsal.sh
bash tools/notification-failure.sh
bash tools/failure-injection.sh "run"                  # API on :8016
python tools/build-week16-report.py''')
for f, cap in [('test-01-phpunit-week16.jpg', 'Figure A1. Backend tests (evidence 01).'),
               ('test-06-flutter-tests.jpg', 'Figure A2. Flutter tests (evidence 08).'),
               ('test-13-log-envB-before-locks.jpg', 'Figure A3. Log summary of envB-before: lock errors by statement (PERF-02 diagnosis).')]:
    rpt.image(SS / f, cap, 14)

rpt.save(OUT)
print('wrote', OUT)
