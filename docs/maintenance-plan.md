# Week 17 Handover and Maintenance Plan (Topic 5)

This document is for an **authorised maintainer** taking over the IT Help Desk Ticket Router after the course. It is a handover of a prototype, not an authorisation to run it in production. See the conditional handover statement at the end.

## 1. What is handed over

| Item | Location |
|---|---|
| Backend API (Laravel 13, PHP 8.4) | `backend/` (`README.md` there for framework basics) |
| Web client (Flutter 3.47 Web) | `frontend/` |
| API contract | `docs/openapi.yaml` (checked by `tools/openapi-check.py`) |
| Architecture and decisions | `docs/architecture-alternatives.md`, `docs/deployment-monitoring-diagram.svg`, `docs/data-model.svg`; earlier ADRs in each week's report |
| Operations | `tools/deploy.sh`, `tools/env-b.sh`, `tools/rollback-rehearsal.sh`; `docs/monitoring-runbook.md` and `docs/rollback-plan.md` (carried over from Week 16) |
| Tests | `backend/tests` (95), `frontend/test` (28), `tools/uat-run.mjs` (12 UAT cards), `tools/load-test.mjs` |
| Configuration example | `backend/.env.example` (no secrets) |

## 2. Setup, configuration and data model

* **Setup:** see `README.md` → "Run locally". Production-like settings: `tools/env-b.sh` and `tools/deploy.sh` (evaluated in Week 16, `../week16/docs/deployment-evaluation.md`).
* **Configuration:** every key is in `.env.example` with a comment. Secrets (`APP_KEY`, `INTEGRATION_HMAC_KEYS`) are injected by the host and never committed. Rotate the HMAC key by adding a second `keyId:secret` pair, switching the gateway, then removing the old pair.
* **Data model** (`docs/data-model.svg`): `users` (role, specialisation, active) · `tickets` (reference, category, priority, status, SLA dates, encrypted contact/access note, idempotency key) · `ticket_events` (append-only audit with correlation id) · `notification_outbox` · `job_runs` · `support_summaries` · `integration_nonces` · `personal_access_tokens` (hashed). Retention: job runs (500 per job) and nonces are pruned automatically. Tickets and events are kept; define an archive rule with the office (backlog M6).

## 3. Support contacts by role

| Need | Role (not a person) | First step |
|---|---|---|
| A user cannot sign in, or a ticket question | Help desk supervisor | Check the account is active; search the ticket by reference |
| Service down / `/health` not 200 | Lab/IT operator | Monitoring runbook §3 |
| Dead-letter notifications | Help desk supervisor | Operations → Retry / Dismiss with a note |
| Bug or change request | Application maintainer | Change control (§5) |
| Suspected security problem (key leak, data exposure) | IT security officer + maintainer | Rotate keys, revoke tokens (`personal_access_tokens`), keep logs, report per university policy |
| Course or academic questions | Course instructor | n/a |

## 4. Maintenance tasks

| Frequency | Task | Owner | How |
|---|---|---|---|
| Daily | Review dead letters and escalated tickets | Supervisor | Operations screen |
| Daily | Database backup; check that the file exists and its size is plausible | Operator | `deploy.sh` step 2 logic, or the host backup |
| Weekly | Check `/health` warnings, disk space, `perf.log` rotation, `laravel.log` size | Operator | Runbook |
| Monthly | Restore the latest backup into a test copy and run `db-integrity.php` | Operator | Rollback plan option C |
| Monthly | `composer audit`, `flutter pub outdated`, and security updates for PHP/Laravel/Flutter, with tests and a UAT smoke test after each | Maintainer | Change control |
| Each release | Run all tests, the OpenAPI check, a load smoke (peak model), `deploy.sh`, the rollback trigger watch for 30 min | Maintainer + operator | README |
| Each term | Review the SLA hours per category, specialisations, and deactivated agents with the office | Supervisor + maintainer | `TicketCategory::slaHours()`, user admin |
| Yearly | Rotate the HMAC keys and `APP_KEY` (re-encrypt protected fields first), review data retention | Maintainer + security | Runbook |

## 5. Change control

1. Every change starts as an issue: problem, user impact, acceptance criterion.
2. The supervisor approves functional changes. Security-relevant changes also need IT security.
3. Make the change on a branch. Add or adjust a test that fails without the change (as for every Week 15–17 fix).
4. If an endpoint changes: update `docs/openapi.yaml` and run `tools/openapi-check.py` (must pass).
5. Run the full tests, plus a load smoke if a query or job changed, plus the relevant UAT card.
6. Migrations must be additive (expand, then contract). `down()` must work.
7. Release with `tools/deploy.sh <label>`; record the label, date, changes and approver in the change log.

## 6. Known limitations (carried into the handover)

1. Lab database is SQLite; the target MySQL/MariaDB has never been run or measured.
2. No endurance test; capacity above 20 concurrent users is unknown.
3. UAT is a facilitated dry run; the stakeholder session and sign-off are pending.
4. Notifications use the `log` driver; no approved mail/SMS relay is connected.
5. No external uptime monitor or CI pipeline.
6. Flutter Web keeps the token in memory only, so a page reload signs the user out (a security choice; known usability cost).
7. Search on subject uses `LIKE '%term%'` (no full-text index); fine at office scale, re-measure at growth.
8. No accessibility audit with assistive technology.

## 7. Maintenance backlog (prioritised)

| # | Item | Why | Effort |
|---|---|---|---|
| M1 | MySQL/MariaDB migration + re-run of the Week 16 workload | Pilot condition; SQLite limits | 1–2 days |
| M2 | CI pipeline: tests + OpenAPI check + deploy | Remove manual steps | 1 day |
| M3 | External uptime monitor and paging rota | Pilot condition | 0.5 day |
| M4 | Approved relay (`NOTIFY_DRIVER=http`) | Real notifications | 1 day + approval |
| M5 | Accessibility review (screen reader, contrast) | Inclusion | 1 day |
| M6 | Ticket archive/retention rule | Data minimisation | 0.5 day |
| M7 | CSV export of the daily summary (CR-07) | Director's request | 0.5 day |

## 8. Conditional handover statement

> **Demonstrated:** the complete bounded workflow (submission → rule-based routing → work → confirmation → closure), SLA escalation and reassignment, notification delivery with bounded retries and manual handling, role-based access control, protected data exchange, safe failure behaviour, performance at 20 concurrent users on staging-like settings, a repeatable deployment, and a rehearsed rollback. All of it was tested with fictional data on a lab machine.
>
> **Not demonstrated (future operational work):** operation on the university's servers and database engine, real notification delivery, multi-hour stability, stakeholder acceptance, external monitoring, and backup operation over time.
>
> The system is handed over as a **prototype ready for a supervised pilot** once the conditions in the Week 16 readiness recommendation and backlog items M1–M3 are complete. It is **not authorised for production use** by this handover.
