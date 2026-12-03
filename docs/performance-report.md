# Week 16 Performance and Reliability Report (Topics 2 and 3, Hands-on Parts 2 and 3)

Run date: 2 December 2026 (UTC timestamps in the JSON evidence: 1 December 16:21–17:30 UTC). Hardware: Ryzen 5 3500U, 4 cores/8 threads, 7 GB RAM, Windows 10. Software: PHP 8.4.14, SQLite 3.50, Node 24.12, Laravel 13. Data: fictional (`*.example.test`); every B run starts from the same reset state (6,002 seeded + 6,000 workload tickets, 16 load requesters). Raw results: `evidence/perf/<run>-results.json`, `-perf.log`, `-integrity-*.json`, `-job-runs.json`.

Observations (what was measured) are kept apart from interpretation (what it means) and recommendations.

## 1. Runs in order

| Run | Code | Environment | Why |
|---|---|---|---|
| `envA` | Week 16 initial | A (dev server) | Reference: how the system was demonstrated until now |
| `envB-before` | Week 16 initial | B (staging-like) | Effect of deployment configuration only |
| `envB-fix1` | + PERF-02a (WAL, busy_timeout), PERF-03 (dispatcher drains) | B | Re-test after the first fixes |
| `envB-fix2` | + PERF-02b (IMMEDIATE transactions) | B | Fix 1 did not remove the lock errors; root cause found |
| `envB-fix3` | + PERF-04 (cooperative SLA scan), DEF-W16-01 (metrics file read) | B | Remaining errors and latency spikes |
| `envB-fix3-storm` | same as fix3 | B, scheduler paused, SLA breach storm triggered mid-peak | Verify PERF-04 deliberately, not by luck |
| `envB-fix4-storm` | + PERF-05 (chunks of 25, max 200 alerts per scan run) | same storm test | fix3-storm still failed |

## 2. Results (observations)

Latency in ms, measured at the client. "err" = 5xx + network/timeouts. CPU = php processes, % of one core (average). No run produced a 429.

| Run | Model | Requests | req/s | p50 | p95 | p99 | max | 5xx | err % | CPU % |
|---|---|---|---|---|---|---|---|---|---|---|
| envA | baseline | 20 | 0.7 | 436 | 578 | 632 | 632 | 0 | 0.00 | 33 |
| envA | ordinary | 354 | 2.0 | 997 | **2,114** | 3,349 | 3,902 | 1 | 0.28 | 92 |
| envA | peak | 438 | 2.4 | 6,798 | **9,159** | 10,395 | 11,162 | 0 | 0.00 | 99 |
| envA | spike | 110 | 2.4 | 7,524 | 10,373 | 10,467 | 10,598 | 0 | 0.00 | 97 |
| envB-before | baseline | 29 | 1.0 | 45 | 61 | 63 | 63 | 0 | 0.00 | 4 |
| envB-before | ordinary | 453 | 2.5 | 43 | 71 | 98 | 145 | 1 | 0.22 | 9 |
| envB-before | peak | 3,344 | 18.6 | 58 | 146 | 258 | 581 | **118** | **3.53** | 66 |
| envB-before | spike | 1,760 | 39.1 | 160 | 1,792 | 1,978 | 2,396 | **449** | **25.51** | 161 |
| envB-fix1 | ordinary | 438 | 2.4 | 46 | 67 | 116 | 740 | 3 | 0.68 | 11 |
| envB-fix1 | peak | 3,416 | 19.0 | 48 | 87 | 118 | 447 | **115** | **3.37** | 67 |
| envB-fix1 | spike | 2,688 | 59.7 | 85 | 1,188 | 1,636 | 1,770 | **751** | **27.94** | 271 |
| envB-fix2 | ordinary | 443 | 2.5 | 44 | 71 | 3,818 | 5,809 | 1 | 0.23 | 17 |
| envB-fix2 | peak | 3,355 | 18.6 | 59 | 115 | 174 | 823 | 2 | 0.06 | 84 |
| envB-fix2 | spike | 1,943 | 43.2 | 261 | 1,437 | 1,658 | 1,801 | 7 | 0.36 | 248 |
| **envB-fix3** | peak | 3,400 | 18.9 | 48 | **95** | 149 | 415 | **0** | **0.00** | 67 |
| **envB-fix3** | spike | 1,941 | 43.1 | 317 | 1,345 | 1,660 | 2,398 | **0** | **0.00** | 229 |
| envB-fix3-storm | peak | 3,184 | 17.7 | 54 | 133 | 697 | **10,567** | **3** | 0.09 | 74 |
| **envB-fix4-storm** | peak | 3,417 | 19.0 | 45 | **85** | 144 | 1,291 | **0** | **0.00** | 60 |

Baseline per endpoint (p50, ms): A `GET /tickets` 407, `GET /tickets/{id}` 412, `POST /tickets` 486. B `GET /tickets` 40–45, `GET /tickets/{id}` 35–37, `POST /tickets` 47–60.

Server-side signals:

| Signal | envA | envB-before | envB-fix1 | envB-fix2 | envB-fix3 |
|---|---|---|---|---|---|
| "database is locked" lines in `laravel.log` | present (job failed, 1 × 503) | 1,164 | 1,666 | 2 | **0** |
| SLA scan runs failed / total | 2 / 2 | 2 / 2 | 2 / 2 | 0 / 2 | 0 / 3 |
| Outbox pending after the run | 267 | 2,193 | 548 | 323 | see JSON |
| Messages per dispatcher run (max) | 25 | 25 | 995 | 3,426 | 3,399 |
| Duplicate references / idempotency keys | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| `/health` after the run | 200 | 200 | 200 | 200 | 200 |

## 3. Interpretation

1. **The development server was the main latency bottleneck (PERF-00, configuration).** Environment A spends about 400 ms per request booting Laravel without an opcode cache, on one process. It saturates at about 2.4 req/s, so latency becomes queueing time: peak p95 9.2 s, with CPU pinned at about one core. The same code in B (OPcache, cached config, 4 workers) answers the same requests in 40–60 ms and sustains about 19 req/s at peak with p95 under 150 ms. The code did not change, so this is a deployment finding. The system must never be demonstrated to users, or deployed, on `artisan serve`.
2. **Concurrency exposed SQLite write contention (PERF-02).** Once B removed the CPU bottleneck, writers collided. 9% of `POST /tickets` failed at peak with a safe 503. The first fix (WAL + 5 s busy timeout) **did not help** (fix1: 3.37%). The log showed why: the failing statements were `update "cache"` (rate-limit counters) and `insert into "tickets"`. Both run inside *deferred* transactions that read first and then try to write. SQLite answers BUSY to that upgrade immediately and does not apply the busy timeout. Starting write transactions as `IMMEDIATE` removed the errors: fix2 had 0.06%, and its only peak 5xx were the metrics bug below. This is why the first fix is kept in the record: the evidence changed the diagnosis.
3. **The notification dispatcher could not keep up (PERF-03).** One batch of 25 per minute meant 2,193 messages were still waiting after envB-before. Notification delay grew to many minutes during a peak, defeating the purpose of SLA alerts. Draining batches for up to 40 s per run cleared up to 3,426 messages per run.
4. **Background jobs and users share one write lock (PERF-04).** In fix2, the first SLA scan wrote 1,696 breaches. During that time, requests waited up to 5.8 s, and one exceeded the 5 s busy timeout (503). Every authenticated request writes (Sanctum `last_used_at`, rate-limit counters), so reads were affected too. The scan now commits per chunk of 100 tickets and pauses 25 ms between chunks; the dispatcher pauses 10 ms between batches.
5. **First-run alert storm (PERF-05).** See section 4. Capping alerts per run fixed what chunking alone did not.
6. **A defect in the new monitoring code appeared only under load (DEF-W16-01).** `GET /ops/metrics` returned 500 because Windows blocks reads of `perf.log` while another worker holds the append lock. It now waits for a shared lock and never fails because of the metrics file.
7. **Spike behaviour is safe but slow.** With zero think time, 20 VUs push B past capacity. p95 rises to about 1.3 s and the last 10-second bucket reaches about 2.1 s, but after the fixes there are no errors, no duplicates (idempotency held), and `/health` stays 200. This is graceful degradation, not capacity.
8. **What did *not* happen:** no 429s (the per-user limit of 120/min is above a fast human's rate, and peak VUs averaged about 56 req/min), no memory growth within a run (php ≤ 400 MB in total across 4 workers), and no data damage. The absence of failures here does not prove that longer or larger loads are safe (see limitations).

## 4. Breach storm under load (PERF-04 and PERF-05 verification)

In `envB-fix3` the big first SLA scan happened, by chance, during the login phase, so the clean result did not prove PERF-04. The storm was therefore repeated **on purpose**: the scheduler was paused, and an SLA scan over about 1,700 overdue tickets was started 30 s into the measured peak window (`TRIGGER_SLA_AT=115`).

| Run | Scan | Worst 10-s bucket (p95) | 5xx | Overall p95 |
|---|---|---|---|---|
| envB-fix3-storm (chunks of 100, no cap) | 1,696 breaches in one run, 10.9 s | **10,013 ms** | 3 | 133 ms |
| envB-fix4-storm (chunks of 25, max 200 alerts) | 200 breaches; 1,501 deferred to later runs; 4.1 s | **609 ms** | 0 | 85 ms |

Interpretation: committing in smaller chunks alone was **not enough**. A backlog of overdue tickets still produced one long burst of writes; each breach writes the ticket, an event, and 2 outbox rows. Capping new alerts per run (PERF-05) bounds that burst. The remaining alerts follow 5 minutes later, so nothing is lost (PHPUnit `test_perf05_alerts_are_capped_per_run_and_completed_later`). An alert storm on the first run after a deploy is a realistic risk: the backlog of old open tickets becomes overdue the moment SLA monitoring is switched on. 1,700 escalation messages to one supervisor would also be useless to a human.

## 5. Controlled failure: notification relay (Hands-on Part 3)

Prediction (written before running `tools/notification-failure.sh`):

| Step | Predicted |
|---|---|
| N1 relay answers 503 | Ticket submission still 201; messages go to `retrying` with growing delay; `/health` 200 |
| N2 relay recovers | Next dispatch sends them; log `notification.sent_after_retry` |
| N3 relay answers 422 | No retry; `dead_letter` after 1 attempt; `/health` warning; `/ops/metrics` alert |
| N4 supervisor retries after fixing the cause | Message sent; warning clears |

Actual result (`evidence/05-notification-failure.txt`): **all four predictions held.** N1: ticket 201; 2 messages `retrying` after attempts 1 and 2 (backoff about 2 s, then about 3.3 s with jitter); `/health` 200. N2: `notification.sent_after_retry` at attempt 3. N3: `dead_letter` after 1 attempt (`http_422`, `permanent_rejection`); `/health` `notifications: attention`; `/ops/metrics` alert. N4: Retry, then sent; health back to `ok`. The relay log shows the same Idempotency-Key reused on each retry.

## 6. PERF-01: index for the requester list

`evidence/02-query-plan-perf01.txt` shows the SQLite plan for `WHERE requester_id = ? ORDER BY id DESC LIMIT 20` on about 6,900 tickets. **Without** the index, SQLite searches the idempotency index and then `USE TEMP B-TREE FOR ORDER BY` (median 0.868 ms). **With** it, there is a single index search and no sort (median 0.085 ms, about 10× faster). At this table size the query is a small part of a 40–60 ms request, so the index matters for growth (a full term of history), not for today's latency.

## 7. Other defects found during Week 16

| ID | Found by | Fix | Re-test |
|---|---|---|---|
| DEF-W16-01 | `/ops/metrics` 500 under load (Windows file lock) | shared lock read, never fail on the metrics file | envB-fix3: 0 × 5xx on `/ops/metrics` |
| UX-W16-01 | Screenshot review: Operations screen went blank (spinner) after every action | keep the last data, thin progress bar, "Could not refresh" banner with data age | Flutter OT-07; screenshot ui-07 |
| TEST-W16-01 | Tests failed while staging caches were active (cached config overrides phpunit env) | `deploy.sh` clears caches before tests; `phpunit.xml` pins `FRONTEND_ORIGINS` | 90/90 |
| DEF-W16-02 | Drain loop could retry a message twice in one run (sub-second delays truncate to whole seconds in SQLite) | one attempt per message per run | OPS-02, PERF-03 tests |

## 8. Limitations of this evaluation

* One laptop runs the load tool, the proxy, PHP, and the database, so absolute numbers are pessimistic and shared-CPU effects are mixed in. Each run was done once (no repeated trials), so differences under about 20% are not significant.
* The client and server share a machine, so network latency and TLS cost are not included.
* No endurance run (hours). Memory growth, log growth, and token-table growth over a working day are untested.
* SQLite is the lab database. MySQL/MariaDB (the target) has row-level locking and will behave differently, so the PERF-02 fixes are SQLite-specific and the result must be re-measured there.
* `lb.mjs` is a simple Node proxy, not nginx; its overhead is included in B's numbers.
* 20 VUs is the largest model, so capacity above 20 concurrent users is unknown.
