# IT Help Desk Ticket Router (Project 16)

PFEBSIT 002 Integrative Programming and Technologies 2, Weeks 13–18 individual project.
Current milestone: **Week 17: UAT, Documentation and Evaluation (SA9 and AS3)**.

| Layer | Technology |
|---|---|
| Web client | Flutter Web (Flutter 3.47, Dart 3.13) in `frontend/` |
| Backend API | Laravel 13 (PHP 8.4) with Laravel Sanctum in `backend/` |
| Database | SQLite for the lab (WAL, IMMEDIATE transactions). MySQL/MariaDB is the deployment target. |
| Automation | Laravel scheduler: SLA scan, notification outbox dispatcher, daily summary |
| API contract | OpenAPI 3.1 in `docs/openapi.yaml` (all 20 operations, checked against the live API) |

> Prototype for coursework. It uses fictional data only and is **not production ready**. See `docs/maintenance-plan.md` §8 (conditional handover statement).

Week 17 starts from the Week 16 code (`../week16`, unchanged).

## What changed in Week 17

| Change | Why | Where |
|---|---|---|
| UAT plan with 11 measurable acceptance criteria, 12 scenario cards, and a dry-run driver | Topics 1–2, Activity 1 | `docs/uat-plan.md`, `docs/uat-scenarios.md`, `tools/uat-run.mjs` |
| **UAT-F01** lists stopped at the newest 20 tickets → "Showing n of N" + **Load more** | High: supervisor could not reach older or escalated tickets | `ticket_list_screen.dart` |
| **UAT-F02** search by reference or subject (`GET /tickets?q=`) inside the role scope | AC-6: find a ticket in 30 s | `TicketController@index`, list search field |
| UAT-F03 "Escalated" on the ticket page; UAT-F04 plain-language history; CR-05 requesters see "Overdue" and no internal SLA notes | UAT observations | `ticket_detail_screen.dart`, `models/ticket.dart`, `TicketResource` |
| **Complete OpenAPI 3.1** + checker (lint, route coverage, 50 live contract requests) | Topic 5 | `docs/openapi.yaml`, `tools/openapi-check.py` |
| DOC-W17-01 gateway 422 now has the documented `errors` shape | Found by the contract check | `IntegrationTicketController` |
| Architecture alternatives with weighted scoring and sensitivity analysis | Topic 4, Activity 2 | `docs/architecture-alternatives.md`, `tools/score-alternatives.py` |
| Final technical evaluation, handover and maintenance plan, data model, repository guidance | Topics 3 and 5 | `docs/*.md`, `docs/data-model.svg`, `CONTRIBUTING.md` |

## Results

| Check | Result |
|---|---|
| UAT dry run before fixes / retest | 10/12 → **12/12** |
| Backend tests (PHPUnit) | **95/95** |
| Flutter tests | **28/28** |
| OpenAPI: lint, route coverage, live contract | **20/20 operations, 50/50 responses conform** |
| Architecture recommendation | **A** (current monolith) 4.10 vs B 3.55 vs C 3.45; robust to all 56 weight shifts; B wins only under campus-wide growth |

## Week 17 documents (`docs/`)

`uat-plan.md` · `uat-scenarios.md` · `uat-findings.md` · `openapi.yaml` · `final-technical-evaluation.md` · `architecture-alternatives.md` · `maintenance-plan.md` · `monitoring-runbook.md` · `rollback-plan.md` · `data-model.svg` · `deployment-monitoring-diagram.svg`. Evidence and the **Week 17 report (.docx)** are in `evidence/` (index: `evidence/README.md`).

## Run locally

Double-click `RUN.bat`. It starts the API on **:8017**, the scheduler, and the web app on **:5017**.

Or run it manually:

```bash
cd backend
composer install
cp .env.example .env
php artisan key:generate
php artisan migrate:fresh --seed
php artisan serve --port=8017
```

In `.env`, set `REQUIRE_HTTPS=false` (local only), `FRONTEND_ORIGINS=http://localhost:5017`, and `INTEGRATION_HMAC_KEYS=<keyId>:<64 hex chars>`.

```bash
php artisan schedule:work
```

```bash
cd frontend
flutter run -d chrome --web-port 5017 --dart-define=API_BASE_URL=http://127.0.0.1:8017/api/v1
```

Demo accounts (password `Demo-Pass-2026!`, lab only): `student@example.test`, `employee@example.test`, `agent.network@example.test`, `agent.hardware@example.test`, `agent.accounts@example.test`, `supervisor@example.test`.

## Reproduce the Week 17 evidence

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
node tools/serve-web.mjs 5017
```

```bash
node tools/uat-run.mjs retest
```

```bash
python tools/score-alternatives.py
```

```bash
python tools/build-week17-report.py
```

The OpenAPI check needs the API on :8017 with fresh seed data. The UAT run expects a release build (`flutter build web --dart-define=API_BASE_URL=http://127.0.0.1:8017/api/v1`) served on :5017, which is what `serve-web.mjs` does; it resets the database itself. Contribution rules are in `CONTRIBUTING.md`.
