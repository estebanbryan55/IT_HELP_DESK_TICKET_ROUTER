# Week 18 Independent Technical Viva Preparation (Topic 4)

Answer from the code and the evidence, and name the file. If unsure, say so and propose how to verify it ("I would check X by running Y").

## 1. Trace code to behaviour

| Question | Answer and where to point |
|---|---|
| What happens, step by step, when a requester presses **Submit ticket**? | `new_ticket_screen.dart` validates and sends `POST /tickets` with an `Idempotency-Key` → `StoreTicketRequest` validates → `TicketController@store` checks the policy, replays if the key exists → `TicketRouter::open()` in one DB transaction: create the ticket (SLA due from category × priority), write the `created` event, enqueue `ticket.received`, `pickAgent()` (specialist with the lowest open load, else any active agent), `assign()` writes `assigned` + enqueues `ticket.assigned` → 201 `TicketResource` |
| How does the SLA monitor decide to warn or escalate? | `SlaMonitor::checkAge()`: ratio = elapsed / (due − created). ≥ 0.75 and not yet warned → `sla_warned_at`, event, notify the agent; ≥ 1.0 → `sla_breached_at`, event, notify the agent + supervisors; at most 200 new alerts per run (PERF-05) |
| How is a notification delivered and when does it give up? | `NotificationOutbox::dispatchDue()` claims a batch (status `sending`, lease 120 s), calls the gateway outside the transaction; 2xx → sent; 5xx/408/429/timeout → retrying with `RetryPolicy::delayAfter()` (equal jitter) until 4 attempts; other 4xx or attempts exhausted → `dead_letter` |
| Why can a requester never see another person's ticket, even with search? | `TicketController@index` applies the role `where` **before** `status`/`q` filters; `show` calls `authorizeVisible()` → `TicketPolicy::view` → 404 |
| Where is the contact number protected? | `App\Casts\ProtectedString` (encrypt on write, decrypt on read); `TicketResource` masks it unless `viewProtected` |
| How does the gateway signature work? | `MessageSigner::sign()` = HMAC-SHA256(secret, `"{ts}.{nonce}.{body}"`); `VerifyIntegrationSignature` checks key id, ±300 s, constant-time compare, unique nonce |
| How is the readiness check different from liveness? | `HealthController@live` returns immediately; `__invoke` checks DB and cache (critical, 503) and scheduler/dead letters (warnings) |

## 2. Diagnose a hypothetical failure

| Scenario | Diagnosis path | Likely cause and fix |
|---|---|---|
| "Agents stopped getting assignment emails since yesterday." | `/health`: `notifications: attention`? → Operations dead letters → `last_error_code`; `job_runs` for dispatch | relay rejecting (4xx) → fix the address or relay, then Retry; relay down (5xx) → retries then dead letters; scheduler stopped → `scheduler: stale`, start it |
| "The app is slow every few minutes." | `/ops/metrics` slowest route; `perf.log` around the times; `job_runs` durations | background job write burst (as PERF-04/05); check the alert cap and chunk size; on MySQL check locks |
| "A student says they submitted twice and got two tickets." | look up both by requester: same `idempotency_key`? `ticket_events` correlation ids | different keys means two separate form submissions (UI reopened the form); same key is impossible (unique index), so report a bug with both correlation ids |
| "After the release nobody can log in." | `deploy.sh` log; `/health` release; `laravel.log` errors by correlation id | stale cached config (TEST-W16-01 lesson) or a migration failure → automatic rollback; otherwise code-only rollback (R3, about 11 s) |
| "Users see 'temporarily unavailable (ref …)'." | search the ref in `laravel.log`; `/health` | database unavailable → restore the service or the backup (rollback plan C); users recover with Try again |

## 3. Interpret test evidence

* **Why did the first fix for "database is locked" not work?** WAL and busy_timeout help writers wait, but a DEFERRED transaction that reads first and then writes cannot wait: SQLite returns BUSY immediately on the lock upgrade. The log showed it was `update "cache"` (rate limiter) and `insert into "tickets"`. IMMEDIATE transactions took errors from 3.37% to 0.06% (`week16/docs/performance-report.md`).
* **What does p95 = 95 ms at peak mean, and what does it not mean?** 95% of measured requests in the peak window finished within 95 ms on the staging-like setup on one laptop. It says nothing about MySQL, the real network, longer periods, or more than 20 users.
* **Why is UAT 12/12 not proof of acceptance?** It is a facilitated dry run with simulated roles. Acceptance requires the supervisor's decision on the findings and a sign-off.

## 4. Team decisions vs individual work

This is an **individual** project: all decisions and artifacts are the student's. AI assistance was used for code and drafts and is acknowledged in each report. In the viva, point to artifacts you can modify live (see `reflection-and-handover.md` §2) and offer to make a small change on request, for example changing the SLA warning ratio in `.env` and showing the effect in the `sla-scan` test.

## 5. Practice questions (answer aloud, about 1 minute each)

1. Why a transactional outbox instead of sending the email inside the request?
2. What would you change to move from SQLite to MySQL, and what must be re-tested?
3. Show where a 409 is produced and why it is not a 403.
4. How would you rotate the HMAC key without downtime?
5. What does the alert cap trade away?
6. Which residual risk worries you most, and how would you reduce it first?
7. Why is the readiness recommendation conditional?
8. If B (queues) became necessary, what would you change first, and what would stay the same?
