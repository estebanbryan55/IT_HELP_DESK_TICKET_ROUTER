# Week 18 Reflection, Contribution and Next Steps (Topic 5)

> **Note to the student:** the reflection must be in **your own words**. The notes below are drawn from the evidence to help you write it; replace them before you submit. Do not submit this template unchanged.

**Student:** ______________________   **ID:** ____________   **Section:** ________   **Date:** __________

## 1. Achieved outcomes (evidence-based)

| Outcome | Status | Evidence |
|---|---|---|
| Bounded help desk workflow end to end in Flutter Web + Laravel | achieved | demo rehearsal 13/13; UAT dry run 12/12 |
| Automation with bounded retries, recovery and manual handling | achieved | W16 OPS tests and evidence 05 |
| Security controls tested and residual risk stated | achieved | W14–W15 tests; defense notes §3 |
| Performance and deployment evaluated with a conditional decision | achieved with limits | W16 performance report, readiness recommendation |
| Stakeholder acceptance | **not yet** | sign-off sheet prepared (W17) |
| Production authorisation | **not claimed** | handover statement |

## 2. Individual contribution (artifacts I can explain and change live)

This is an individual project. AI assistance (Claude) was used for code, scripts and drafts and is acknowledged in each weekly report. I directed it, ran every test and measurement, and reviewed the results.

| Artifact | What I can show in the viva |
|---|---|
| `backend/app/Services/TicketRouter.php` | routing rule, audit event, outbox in one transaction |
| `backend/app/Services/NotificationOutbox.php`, `RetryPolicy.php` | retry decision, drain loop, dead letter, lease recovery |
| `backend/app/Services/SlaMonitor.php` | warning/breach ratio, alert cap |
| `backend/app/Http/Controllers/Api/TicketController.php` | row scope, `q` search, 404/409 rules, idempotency |
| `frontend/lib/screens/ticket_list_screen.dart`, `operations_screen.dart` | paging, search, stale-data banner |
| `docs/openapi.yaml` + `tools/openapi-check.py` | contract and how it is verified |
| `tools/load-test.mjs`, `perf-run.sh` | workload model in code |
| Live-change offer | e.g. set `SLA_WARNING_RATIO=0.5` and show the effect in OPS-06, or add a field to the OpenAPI schema and watch the contract check fail until the code matches |

## 3. Reflection prompts (write your own answers)

1. **Which decision had the greatest effect on reliability or security, and what evidence changed or confirmed your view?**
   *Notes:* IMMEDIATE transactions (W16). The evidence disproved the first fix. Alternatively: the role scope before search (W17).
2. **Which failure or limitation was hardest to reproduce, and how would you improve the test design?**
   *Notes:* the alert storm (appeared by chance, then missed by chance) and UAT-F01 (invisible with small data). Lesson: control background jobs explicitly; always test with more than one page of data.
3. **What can you explain and modify independently?** Name the exact artifact (see §2).
4. **What should an authorised maintainer verify next, and why is it outside the current evidence?**
   *Notes:* MySQL migration and re-measurement; stakeholder UAT; endurance run. All need the pilot server or real people.
5. **Stakeholder value and ethics.** *Notes:* faster routing and no forgotten tickets for the office; data minimisation (notifications carry only references), privacy of contact details, no real data used, honest limits.

## 4. Responsible transition (handover)

* **Handed over:** the Week 18 folder (final code, `docs/`, tools), the API contract, runbooks, the maintenance plan with backlog M1–M7, and the evidence map.
* **Not authorised:** production use, real personal data, or connection to university systems without written approval.
* **First 30 days for a maintainer:** M1 MySQL + re-run of the workload; M2 CI; M3 uptime monitor; a stakeholder UAT session with sign-off; then a supervised pilot under the Week 16 conditions.

## 5. Next steps (personal learning)

*Write 2–3 concrete items, e.g. "learn MySQL locking and repeat the PERF-02 analysis", "set up a GitHub Actions pipeline for the tests and the OpenAPI check".*
