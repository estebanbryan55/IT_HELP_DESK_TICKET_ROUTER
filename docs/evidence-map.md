# Week 18 Evidence Map: Weeks 13–18 (Topic 1)

This map links each requirement and assessment to the artifact that **proves** it, so a reviewer can open the file instead of trusting a claim. Paths are relative to the project root (`1aaaaa/`). **Strength:** ● demonstrated and reproducible · ◐ demonstrated with a stated limitation · ○ missing or only planned.

## 1. Assessments

| Assessment | Requirement | Evidence | Strength |
|---|---|---|---|
| **SA7** (W13) Automation case | Workflow boundary, trigger decision, screen flow, API contract | `week13/docs/week13_report.md`, `week13/docs/openapi.yaml` | ● |
| | Retry/recovery policy; one recovered transient failure; one permanent failure to human | W13: `week13/evidence/week13_run.md`, `app_structured.log`. Laravel re-implementation: `week16/evidence/05-notification-failure.txt` (N1–N4) | ● |
| | Structured logs, maintainability note | `week13/evidence/app_structured.log`; `week16/docs/monitoring-runbook.md` | ● |
| **SA8 + IA5** (W14) Secure integration | Authentication, RBAC, HTTPS, protected configuration | `week14/evidence/01-phpunit-testdox.txt`, `03-api-adverse-cases.txt`, `Week14_…_Report.docx` | ● |
| | Justified cryptography (HMAC, encryption at rest, hashed tokens) | `week14/evidence/02-gateway-simulator.txt`, `data-flow-diagram.png` | ● |
| | Altered/expired/invalid/unauthorised behaviour; residual risk | `week14/evidence/03-api-adverse-cases.txt`; Week 14 report §residual risk | ● |
| **IA6** (W15) Testing and hardening | Traceable tests (functional, invalid, boundary, interop, auth, reliability, security) | `week15/docs/traceability-matrix.md`, `week15/evidence/04-phpunit-after-fixes.txt` | ● |
| | Flutter state tests + API tests | `week15/evidence/08-flutter-tests.txt`, `05-regression-postman-run.txt` | ● |
| | Fix weaknesses, rerun failures, regression evidence | `week15/docs/defect-log.md` (DEF-01..10), before/after files 01–06 | ● |
| **W16** Performance, reliability, deployment | Workload models (ordinary, peak) | `week16/docs/workload-model.md` | ● |
| | Response time, throughput, errors, resources | `week16/evidence/perf/*` (7 runs), `docs/performance-report.md` | ◐ one laptop, single trials |
| | Monitoring and health signals | `week16/docs/monitoring-runbook.md`, OPS-11/12, screenshots ui-02/03/07 | ● |
| | Environment comparison | `week16/docs/deployment-evaluation.md` (A vs B) | ● |
| | Rollback/recovery rehearsal | `week16/evidence/04-rollback-rehearsal.txt` | ● |
| | Conditional readiness recommendation | `week16/docs/readiness-recommendation.md` | ● |
| **SA9 + AS3** (W17) UAT and technical report | UAT with controlled scenarios, findings, dispositions, retest | `week17/docs/uat-plan.md`, `uat-findings.md`, `week17/evidence/uat/*` | ◐ facilitated dry run; stakeholder sign-off pending |
| | OpenAPI completion | `week17/docs/openapi.yaml` + `evidence/03-openapi-contract-check.txt` (20/20, 50/50) | ● |
| | Repository guidance | `week17/README.md`, `CONTRIBUTING.md` | ● |
| | Architecture alternatives and final recommendation | `week17/docs/architecture-alternatives.md`, `evidence/06-architecture-scoring.txt` | ● |
| | Known limitations, maintenance plan | `week17/docs/maintenance-plan.md` | ● |
| **E3** (W18) Final exam and defense | Complete workflow demo with controlled data and a fallback | `week18/docs/demo-script.md`, `tools/demo-rehearsal.mjs`, `evidence/demo-fallback/index.html`, `evidence/02-demo-preflight.txt` | ● (rehearsed) |
| | Evidence map | this file | ● |
| | Defense of technology, architecture, security, automation, testing, deployment, maintenance | `week18/docs/defense-notes.md`, `viva-prep.md` | ● (prepared; delivery is live) |
| | Individual viva and contribution reflection | `week18/docs/viva-prep.md`, `reflection-and-handover.md` | ◐ reflection must be personalised by the student |

## 2. Common scope requirements (project guide)

| Requirement | Evidence | Strength |
|---|---|---|
| One bounded workflow; users and approval authority identified | `week13/docs/week13_report.md`; `week17/docs/uat-plan.md` §2 | ● |
| Flutter Web: workflow screens, responsive, validation, loading/success/empty/authorisation/network/server-error states | `week15/evidence/screenshots/ui-01..13`, `week15/evidence/08-flutter-tests.txt` (ST-01..12), `week18/evidence/03-flutter-tests.txt` (28 tests) | ● |
| Backend: server validation, auth, RBAC, protected configuration, auditable state changes | `week18/evidence/01-phpunit-final.txt` (98 tests); `ticket_events` (data model) | ● |
| Automation with bounded retries, recovery, structured logs, manual handling of permanent failure | `week16/evidence/05-notification-failure.txt`, OPS-01..15 | ● |
| Controlled data only; no production secrets | Secret scans W14–W18 (`week18/evidence/05-secret-and-config-scan.txt`) | ● |
| Reproducible tests, deployment evaluation, UAT, documentation, maintenance notes | Weeks 15–17 evidence; every README has a "Reproduce" section | ● |
| Individual contribution evidence | `week18/docs/reflection-and-handover.md` §2 (artifact list) | ◐ to be confirmed by the student in the viva |

## 3. Minimum final deliverables

| Deliverable | Where (final) |
|---|---|
| Flutter Web source and responsive workflow evidence | `week18/frontend/`, `week18/evidence/demo-fallback/`, `week17/evidence/screenshots/ui-06-narrow-375-*` |
| Backend source, configuration example without secrets, OpenAPI | `week18/backend/`, `week18/backend/.env.example`, `week18/docs/openapi.yaml` |
| Architecture and data-flow diagrams with decision records | `week18/docs/data-model.svg`, `deployment-monitoring-diagram.svg`, `week14/evidence/data-flow-diagram.png`; ADRs in each weekly report |
| Automation, security, testing, performance, deployment, UAT, recovery evidence | Sections 1–2 above |
| README, limitations, residual risks, maintenance plan, contribution records | `week18/README.md`, `docs/maintenance-plan.md`, `docs/reflection-and-handover.md`, Week 16 risk register |

## 4. Gaps found while building this map (and actions)

| Gap | Action |
|---|---|
| UAT has no real stakeholder signature | Stated as a limitation everywhere it is cited. The sign-off sheet is ready (`week17/docs/uat-findings.md` §4). |
| Week 13 automation evidence came from a different backend (Dart / early Laravel) than the final one | Re-implemented and re-evidenced in Week 16 (OPS tests, evidence 05). The map cites both. |
| Performance numbers come from one laptop | Labelled ◐. The readiness decision stays conditional. |
| Reflection text must be the student's own words | Template plus evidence-based notes provided. The student completes it before submission. |
| MySQL target never run | Listed as pilot condition M1, not claimed anywhere. |
