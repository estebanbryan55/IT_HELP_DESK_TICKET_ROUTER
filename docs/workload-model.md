# Week 16 Workload Models (Topic 1, Activity 1)

Project 16, IT Help Desk Ticket Router. This document defines the workloads before any measurement, so the results can be judged against criteria that were written in advance.

## 1. Performance questions

| # | Question | Type | Model |
|---|---|---|---|
| Q1 | What does one user see when the system is idle? | Baseline | `baseline` |
| Q2 | Does a normal office hour stay fast and error-free? | Load | `ordinary` |
| Q3 | Does a deadline or outage morning (everyone active, twice the ticket submissions) stay usable? | Load (peak) | `peak` |
| Q4 | Under a sudden burst with no think time, does it fail safely and recover without data damage? | Spike | `spike` |
| Q5 | Does it degrade over hours (memory growth, log growth)? | Endurance | **Not run.** See limitations. |

## 2. Context and assumptions (partner office)

* The office serves about 300 requesters (students and employees). It has 3 support agents and 1 supervisor. These figures are the controlled scenario from Week 13.
* On an ordinary day there are about 40 tickets. At most 10 people use the system at the same time.
* On a peak day there is a campus-wide Wi-Fi or LMS outage, or an enrollment deadline. About 20 people are active at once, and many submit tickets within the same hour.
* All accounts and tickets are fictional (`*.example.test`). The data volume is 6,000 historic tickets, about one term of activity, created by `php artisan helpdesk:seed-workload`. The 16 load-test requesters are `load.r01` to `load.r16`.
* **Constraint: the rate limiter stays on.** Each IP may log in 20 times per minute, and each user may make 120 API requests per minute. The tool spaces its logins 3.2 s apart and does not bypass the limiter. A 429 response is counted and reported, not hidden.
* Decision maker: the **help desk supervisor (partner office)** accepts or rejects the readiness recommendation. The **instructor** accepts the evidence for grading.

## 3. Request mix (per virtual user, each loop iteration)

| Role | Action | Share |
|---|---|---|
| Requester | `POST /tickets` (with `Idempotency-Key`) | 15% ordinary, 30% peak/spike |
| | `GET /tickets/{id}` (one of their own) | 15% |
| | `GET /tickets?status=…` | 10% |
| | `GET /tickets` (own list) | the rest |
| Agent | `GET /tickets` (assigned list) | 50% |
| | `GET /tickets/{id}` | 30% |
| | `POST /tickets/{id}/transition` (assigned to in_progress to resolved) | 20% |
| Supervisor | `GET /tickets` (all, paginated) | 40% |
| | `GET /ops/metrics` | 20% |
| | `GET /health` | 20% |
| | `GET /tickets?page=1..20` | 20% |

The automation scheduler (`php artisan schedule:work`) runs during the tests. It dispatches notifications every minute and runs the SLA scan every 5 minutes, so background jobs compete with user requests as they would in real use.

## 4. Models

| Model | VUs (requester/agent/supervisor) | Think time | Warm-up | Measured | Ramp-up |
|---|---|---|---|---|---|
| baseline | 1 / 0 / 0 | 1 s | 5 s | 30 s | none |
| ordinary | 7 / 2 / 1 | 2–6 s (random) | 20 s | 180 s | 150 ms between VU starts |
| peak | 16 / 3 / 1 | 0.5–1.5 s | 20 s | 180 s | 150 ms between VU starts |
| spike | 16 / 3 / 1 | 0 s | none | 45 s | 150 ms between VU starts |

Warm-up requests are excluded from the statistics, so they cover only steady behaviour. Models run one after another, with 5 s of cool-down between them, in a single process that reuses the same login tokens. All tokens are logged out at the end.

## 5. Success thresholds (written before measuring)

| Model | p95 latency | Server errors (5xx + network/timeouts) | Other |
|---|---|---|---|
| baseline | ≤ 300 ms per request | 0 | n/a |
| ordinary | ≤ 500 ms | < 1% | no 429 for normal users |
| peak | ≤ 1,000 ms | < 2% | 429 allowed only for a VU that exceeds 120 req/min |
| spike | not judged on latency | no data damage, no secrets in errors | `/health` returns 200 within 30 s after the burst. The integrity check finds no duplicate references or idempotency keys. |

`409` responses are expected when two VUs signed in as the same agent work the same ticket. The tool reports them as *expected conflicts*, not errors.

## 6. What each model can and cannot prove

| Model | Can show | Cannot show |
|---|---|---|
| baseline | Per-endpoint cost without queuing; the effect of framework boot and opcode caching | Behaviour under concurrency |
| ordinary | Whether a normal hour meets the target on this hardware and configuration | Real network latency (client and server share one PC); browser rendering time |
| peak | Queuing, worker saturation, SQLite write contention, and rate-limiter effects at about 20 concurrent users | Capacity beyond 20 users; behaviour on the production database engine (MySQL/MariaDB); multi-server effects |
| spike | Safe failure and recovery; whether idempotency holds under pressure | A real denial-of-service; long outages |

The tool, the server, and the database all run on one laptop (Ryzen 5 3500U, 4 cores/8 threads, 7 GB RAM, Windows 10). The tool competes with the server for CPU, so the absolute numbers are pessimistic. The **comparison** between environments A and B on the same machine is the more reliable result.

## 7. Alternatives considered for the load tool

| Option | Pros | Cons | Decision |
|---|---|---|---|
| **Custom Node script (`tools/load-test.mjs`)** | No install, same Node version as the Week 15 tools, role-aware request mix, records php CPU/memory, reads the same `perf.log` | Not a standard tool, so a reviewer must read the code | **Selected** |
| k6 / JMeter | Industry-standard, rich reports | Extra install on the lab PC; scripting the role mix, idempotency keys, and token handling is more work for the same evidence | Not selected; recommended for a later CI performance stage |
| Postman collection runner | Already used in Week 15 | Sequential only, so it cannot produce concurrency | Rejected for load (kept for functional regression) |
