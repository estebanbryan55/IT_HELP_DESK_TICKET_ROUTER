# Week 18 Final Demonstration Script (Topic 2)

**Goal:** show the complete bounded workflow working, with meaningful controls, test evidence, and recovery from a prepared failure. Demonstrate the system rather than slides.
**Time box:** 12 minutes demo + defense questions. The automated rehearsal of the same steps takes 2 min 41 s without narration (`evidence/demo-fallback/rehearsal.json`), which leaves about 9 minutes for explanation.
**Data:** fictional only (`php artisan helpdesk:demo-reset`). Never real names, credentials or production URLs on screen.

## 1. Before the session (T–15 min)

1. `cd week18/backend && php artisan helpdesk:demo-reset`. This builds a known starting state: 33 tickets, an escalated Wi-Fi ticket, a printer ticket waiting for confirmation, and one dead letter.
2. Start the API: `php artisan serve --port=8018` (or `RUN.bat`), the scheduler `php artisan schedule:work`, and the web build `node tools/serve-web.mjs 5018`.
3. `bash tools/demo-preflight.sh` must show **0 failures**. It checks versions, liveness/readiness/release, scheduler, logins, demo state and fallback files.
4. Open four browser profiles or windows, one per role (requester, employee, agent, supervisor), plus one terminal in `week18/backend`.
5. Close other applications and turn off notifications. Set the projector resolution to 1366×768 or larger and browser zoom to 100%.

## 2. Narrative (what to do and what to say)

| # | Time | Action | Say (one or two sentences) | Success criterion |
|---|---|---|---|---|
| 1 | 0:00 | Terminal: `curl …/health` | "Readiness ok, release 2026.12.08-final, scheduler running: this is the build in my portfolio." | `status: ok`, release label |
| 2 | 0:40 | Requester signs in | "Sam sees only his own tickets; the token lives in memory only." | own list only |
| 3 | 1:20 | New ticket: Network, VPN subject; first try Submit empty, then fill in | "Validation happens in the app and again on the server; one Idempotency-Key per form stops duplicates." | field messages, then a reference |
| 4 | 2:30 | Open the new ticket | "Routing ran in the same request: Nico is the network specialist with the lowest load." | agent = Nico Network |
| 5 | 3:00 | Terminal: `bash tools/demo-access-check.sh VPN` | "Another requester gets 404, not 403, so ticket ids cannot be probed." | HTTP 404, generic body |
| 6 | 3:40 | Agent: search VPN, Start work, Resolve with note | "Agent actions are allowed by role and assignment; the requester is notified through the outbox." | status Resolved |
| 7 | 5:00 | Employee: printer ticket, Confirm fixed | "History is the append-only audit trail." | Closed + 5 history entries |
| 8 | 6:00 | Supervisor: search Wi-Fi, open it | "The SLA monitor escalated it and notified me; requesters only see 'Overdue'." | Escalated chip |
| 9 | 7:00 | Supervisor: Operations | "Readiness, p95 latency, jobs, dead letters; every alert has an owner." | dead letter listed |
| 10 | 7:40 | Retry the dead letter | "A permanent failure waits for a person; Retry gives a new bounded budget." | "Retry done" |
| 11 | 8:20 | **Prepared failure:** stop the API, start it with the missing DB (`DB_DATABASE=missing php -S …`, or Ctrl+C plus the `outage` command on the cue card); requester presses Refresh | "Users get a plain message with a reference; readiness says degraded and liveness stays up." | safe message with ref |
| 12 | 9:30 | Restore the API; requester presses Try again | "Recovered without signing in again; no data lost." | list back |
| 13 | 10:10 | Terminal: `grep … laravel.log` | "One correlation id joins the request, the log, the audit row and the outbox row." | same id on 3 lines |
| 14 | 10:50 | Show `evidence-map.md` and the test totals | "98 backend and 28 Flutter tests, OpenAPI 50/50, UAT 12/12 in the dry run, load test p95 under 100 ms at 20 users." | n/a |
| 15 | 11:30 | Limits | "Not production-ready: SQLite in the lab, no endurance run, stakeholder UAT pending." | n/a |

**Cue card for the prepared failure** (in a second terminal in `week18/backend/public`):

```bash
DB_DATABASE=missing.sqlite php -S 127.0.0.1:8018 ../vendor/laravel/framework/src/Illuminate/Foundation/resources/server.php
```

To recover, stop that server (Ctrl+C) and start the normal one again:

```bash
php artisan serve --port=8018
```

## 3. If something goes wrong (recovery plan)

| Problem | Recovery (≤ 1 min) |
|---|---|
| A step went wrong (wrong click, wrong state) | `php artisan helpdesk:demo-reset` (5 s), then sign in again and continue from that step |
| Login rate-limited (429) after repeated logins | Use another prepared role window; the limit resets after 1 min |
| Web app does not load | Run `node tools/serve-web.mjs 5018` again; if the build is missing, use the fallback |
| API will not start / port in use | Stop the process on :8018 (Task Manager or `tools/env-b.sh stop`), start again |
| Laptop or projector failure | **Fallback:** open `evidence/demo-fallback/index.html` (offline, 13 recorded steps with the same narration), then answer questions from the evidence map |

## 4. What the demo shows (mapped to the module requirements)

Normal end-to-end transaction (steps 2–7) · access control (2, 5, 6) · validation (3) · automation and notification (4, 8–10) · logs (13) · test evidence (14) · controlled recovery path (11–12) · honest limits (15).
