# Week 17 Evidence Index (UAT, Documentation and Evaluation: SA9 and AS3)

Run date: 2 December 2026 (Asia/Manila). Release `2026.12.01-w17`. API on :8017, release web build on :5017, headless Microsoft Edge. Fictional data only, reset before each run.

**Report: `Week17_Project16_IT_Help_Desk_Ticket_Router_Report.docx`**

| File | What it shows |
|---|---|
| `01-phpunit-week17.txt` | 95/95 backend tests (90 earlier + 5 Week 17 UAT-fix tests) |
| `02-flutter-tests.txt` | 28/28 Flutter tests (24 earlier + UT-01..04) |
| `03-openapi-contract-check.txt` | OpenAPI lint, route coverage 20/20, 50 live requests over all 20 operations: all conform (after the DOC-W17-01 fix) |
| `04-failure-injection-regression.txt` | Week 15/16 failure checks still hold: readiness 503, liveness 200, safe 503, recovery, gateway timeout 11 s |
| `05-secret-and-config-scan.txt` | No secrets outside `.env`; no tokens or password in the evidence |
| `06-architecture-scoring.txt` | Weighted scoring and three sensitivity tests (Activity 2) |
| `uat/before-fixes-results.md` / `.json` + `uat/before-fixes/*.jpg` | UAT dry run before fixes: 10/12, one screenshot per scenario |
| `uat/retest-results.md` / `.json` + `uat/retest/*.jpg` | Retest on the final build: 12/12 |

## Screenshots (`screenshots/`)

| File | Content |
|---|---|
| `ui-01-list-showing-20-of-n-load-more.jpg` | UAT-F01: "Showing 20 of 32" and **Load more** |
| `ui-02-list-after-load-more-all-shown.jpg` | After Load more: all tickets listed |
| `ui-03-search-no-match.jpg` | UAT-F02: search with a helpful empty state |
| `ui-04-requester-sees-overdue-not-escalated.jpg` | CR-05: the requester sees "Overdue" |
| `ui-05-requester-history-plain-language-no-internal-notes.jpg` | UAT-F04 + CR-05: plain history, no internal notes |
| `ui-06-narrow-375-search-field.jpg` | Search at 375 px |
| `uat-01-before-vs-retest.jpg` | UAT before and after table |
| `diagram-01-data-model.jpg`, `diagram-02-deployment-monitoring.jpg` | Final data model and deployment/monitoring view |
| `test-01..06` | The text records above rendered as images |
