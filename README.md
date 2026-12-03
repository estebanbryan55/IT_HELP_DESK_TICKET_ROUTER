# IT Help Desk Ticket Router (Project 16): Final Solution

PFEBSIT 002 Integrative Programming and Technologies 2, Weeks 13–18 individual project.
Milestone: **Week 18: Final Examination, Demonstration and Technical Defense (E3)**. Release **`2026.12.08-final`**.

| Layer | Technology |
|---|---|
| Web client | Flutter Web (Flutter 3.47, Dart 3.13) in `frontend/` |
| Backend API | Laravel 13 (PHP 8.4) with Laravel Sanctum in `backend/` |
| Database | SQLite for the lab (WAL, IMMEDIATE transactions). MySQL/MariaDB is the deployment target. |
| Automation | Scheduler: SLA scan (5 min), notification outbox dispatcher (1 min), daily summary (17:00) |
| API contract | `docs/openapi.yaml` (OpenAPI 3.1, 20 operations, verified against the live API) |

> Coursework prototype with fictional data only. **Ready for a supervised pilot under stated conditions; not authorised for production** (`docs/maintenance-plan.md` §8).

Week 18 is built from the Week 17 code (`../week17`, unchanged). It adds the demo tooling and the defense material only; the product itself is unchanged from Week 17.

## What the system does

A requester (student or employee) reports an IT problem. The ticket is **routed automatically** in the same request to the least-loaded active agent who specialises in its category. The agent works and resolves it, and the requester confirms the fix or reopens the ticket. An **SLA monitor** warns agents at 75% of the SLA and **escalates** breaches to the supervisor. It also reassigns tickets of agents who were deactivated. Every change is audited, and every notification is queued in the same transaction (**transactional outbox**). Notifications are delivered with **bounded retries**; anything that cannot be delivered goes to a **dead letter** for the supervisor to handle. A signed email gateway can also create tickets.

## What changed in Week 18

| Item | Purpose | Where |
|---|---|---|
| `php artisan helpdesk:demo-reset` | Known demo starting state in seconds (tested, refuses production) | `app/Console/Commands/DemoReset.php`, `tests/Feature/Week18DemoResetTest.php` |
| `tools/demo-preflight.sh` | 20-point environment check before the demo | `evidence/02-demo-preflight.txt` |
| `tools/demo-rehearsal.mjs` | Timed rehearsal of the demo story; records the **fallback** walkthrough | `evidence/demo-fallback/index.html` |
| `tools/demo-access-check.sh` | Live access-control demonstration (404) without exposing tokens | `evidence/06-demo-access-check.txt` |
| Evidence map, demo script, defense notes, viva prep, red-team review, mock defense, reflection and handover | Topics 1–5, Activities 1–2 | `docs/` |

## Final verification

| Check | Result |
|---|---|
| Backend tests (PHPUnit) | **98/98** (375 assertions) |
| Flutter analyze / tests | clean / **28/28** |
| OpenAPI lint, route coverage, live contract | **20/20 operations, all responses conform** |
| UAT dry run (12 cards) | **12/12** (stakeholder sign-off pending) |
| Demo preflight | **20/20 PASS** |
| Demo rehearsal | 13/13 steps, 2 min 41 s automated |
| Secret/config scan | clean |
| Performance (Week 16, staging-like, 20 users) | p95 85–95 ms, 0 errors |

## Portfolio index (Weeks 13–18)

| Week | Focus | Report and key evidence |
|---|---|---|
| 13 | Automation foundation (SA7) | `../week13/docs/week13_report.md`, `../week13/evidence/` |
| 14 | Secure integration (SA8, IA5) | `../week14/evidence/Week14_Project16_IT_Help_Desk_Ticket_Router_Report.docx` |
| 15 | Testing and hardening (IA6) | `../week15/evidence/Week15_Project16_IT_Help_Desk_Ticket_Router_Report.docx` |
| 16 | Performance, reliability, deployment | `../week16/evidence/Week16_Project16_IT_Help_Desk_Ticket_Router_Report.docx` |
| 17 | UAT, OpenAPI, evaluation (SA9, AS3) | `../week17/evidence/Week17_Project16_IT_Help_Desk_Ticket_Router_Report.docx` |
| 18 | Final demo and defense (E3) | `evidence/Week18_Project16_IT_Help_Desk_Ticket_Router_Report.docx`, `docs/evidence-map.md` |

## Week 18 documents (`docs/`)

| Document | Content |
|---|---|
| `evidence-map.md` | Requirements and assessments mapped to artifacts, with strength ratings and gaps |
| `demo-script.md` | 12-minute narrative, cue card, recovery plan |
| `defense-notes.md` | Boundaries, 13 decisions with alternatives, controls, residual risks |
| `viva-prep.md` | Code-to-behaviour traces, failure diagnoses, evidence interpretation, practice questions |
| `red-team-review.md` | Activity 1: 12 challenges, 11 changes |
| `mock-defense.md` | Activity 2: four timed parts |
| `reflection-and-handover.md` | Reflection template (**to be personalised**), contribution, transition |

Final product documents, carried forward: `openapi.yaml`, `data-model.svg`, `deployment-monitoring-diagram.svg`, `maintenance-plan.md`, `monitoring-runbook.md`, `rollback-plan.md`.

## Run the final demonstration

```bash
cd backend && php artisan helpdesk:demo-reset
```

```bash
cd backend && php artisan serve --port=8018
```

```bash
cd backend && php artisan schedule:work
```

```bash
cd frontend && flutter build web --release --dart-define=API_BASE_URL=http://127.0.0.1:8018/api/v1
```

```bash
node tools/serve-web.mjs 5018
```

```bash
bash tools/demo-preflight.sh
```

Then follow `docs/demo-script.md`. Run the preflight just before you start: it must show 0 failures. `RUN.bat` starts the API, the scheduler and a debug web app (:5018) in separate windows.

Demo accounts (password `Demo-Pass-2026!`, lab only, fictional): `student@example.test`, `employee@example.test`, `agent.network@example.test`, `agent.hardware@example.test`, `agent.accounts@example.test`, `supervisor@example.test`.

If the live demo fails, open `evidence/demo-fallback/index.html`.

## Reproduce the final evidence

```bash
cd backend && php artisan test
```

```bash
cd frontend && flutter test
```

```bash
python tools/openapi-check.py
```

```bash
node tools/uat-run.mjs final
```

```bash
node tools/demo-rehearsal.mjs
```

```bash
bash tools/secret-scan.sh
```

```bash
python tools/build-week18-report.py
```

The OpenAPI check needs the API on :8018 with fresh seed data. The UAT run and the rehearsal need the web build served on :5018; they reset the database themselves.

## Known limitations

SQLite in the lab (MySQL never run) · no endurance test, and capacity above 20 users is unknown · UAT is a facilitated dry run without stakeholder sign-off · notifications use the log driver · no CI pipeline or external monitoring · all measurements come from one laptop. Details and the backlog are in `docs/maintenance-plan.md`. Contribution rules are in `CONTRIBUTING.md`.
