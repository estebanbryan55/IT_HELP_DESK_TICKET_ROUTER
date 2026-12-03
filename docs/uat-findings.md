# Week 17 UAT Findings, Dispositions and Retest (Topic 2)

**How the findings were obtained (read this first).** The scenarios were run as a **facilitated dry run**: the student developer acted as facilitator, and `tools/uat-run.mjs` executed every scenario card in the real web build against the real API, verifying each outcome in the database. Findings also come from reviewing the screenshots of each step. Roles were simulated with the fictional accounts. **No external stakeholder has signed yet.** The decisions below are the developer's *proposed* dispositions under the acceptance rules in `uat-plan.md`. They must be confirmed by the help desk supervisor at the stakeholder session (sign-off sheet at the end). The retest used the same cards and data.

## 1. Results

| Scenario | Criterion | Dry run (before fixes) | Retest (after fixes) |
|---|---|---|---|
| UAT-01 Submit a valid ticket | AC-1, AC-3 | Pass (6 interactions) | Pass |
| UAT-02 Validation before sending | AC-2 | Pass (3/3 messages, nothing sent) | Pass |
| UAT-03 Agent resolves | AC-4 | Pass (5 interactions) | Pass |
| UAT-04 Requester confirms | AC-4 | Pass | Pass |
| UAT-05 Not fixed → agent told | AC-5 | Pass | Pass |
| UAT-06 Reassign | AC-3 | Pass | Pass |
| UAT-07 Find older ticket by reference | AC-6 | **Fail**: not reachable (list stops at 20 of 34) | **Pass**: found by search in 5 s |
| UAT-08 Escalated on list and page | AC-7 | **Fail**: the escalated ticket was not reachable at all | **Pass**: found by search; "Escalated" on list and page; supervisor notified |
| UAT-09 Handle failed notification | AC-8 | Pass | Pass |
| UAT-10 No access to others' tickets | AC-9 | Pass (404, nothing leaked) | Pass |
| UAT-11 Outage message and recovery | AC-10 | Pass | Pass |
| UAT-12 Phone width | AC-11 | Pass (no overflow) | Pass |
| **Total** | | **10/12** | **12/12** |

Records: `evidence/uat/before-fixes-results.md`, `evidence/uat/retest-results.md` (with JSON), screenshots in `evidence/uat/<run>/UAT-xx.jpg`.

## 2. Findings log

| ID | Found in | Observation | Class | Severity | Proposed disposition | Fix | Retest |
|---|---|---|---|---|---|---|---|
| **UAT-F01** | UAT-07, UAT-08 | Every list shows only the newest 20 tickets. The API pages results but the app never asked for page 2. The supervisor cannot reach older tickets, including an **escalated** one. | Defect | **High** (blocks AC-6 and AC-7) | **Fix now** | "Showing n of N" + **Load more** (`meta.last_page`) | UAT-07/08 Pass; Flutter UT-01; PHPUnit `test_uat_f01_*` |
| **UAT-F02** | UAT-07 | Even with paging, finding one reference among hundreds takes too long (AC-6: 30 s) | Change request | Medium | **Approve, fix now** (small, inside scope) | `GET /tickets?q=` (reference prefix or subject; inside the role scope; wildcards escaped; max 60) + search field | Found in 5 s; UT-02; 3 PHPUnit tests incl. no access widening |
| **UAT-F03** | UAT-08 | The ticket page showed only "SLA overdue", not that it was escalated | Defect | Low | Fix now | "Escalated" chip for staff | UAT-08 Pass |
| **UAT-F04** | Screenshot review (UAT-03/04) | History read "Assigned → Assigned", "Status Changed → In Progress" | Change request | Low | Fix now | Plain-language history ("Assigned to an agent", "Work started", "Reopened: not fixed yet") | UT-04; screenshot |
| **CR-05** | Screenshot review (UAT-01) | Requesters saw the internal word "Escalated", and SLA notes such as "escalated to supervisor" | Question → change | Low | Requesters see "Overdue"; internal SLA notes hidden from requesters | `staff` flag in the list; resource hides `sla_*` notes | UT-03; PHPUnit `test_uat_f03_*` |
| **DOC-W17-01** | OpenAPI contract check | Gateway 422 "Requester is not registered." lacked the documented `errors` object | Defect (contract) | Medium | Fix now | Same shape as all 422s | Contract check 50/50; `IntegrationSignatureTest` |
| CR-06 | Discussion | Attach a screenshot or photo to a ticket | Change request | n/a | **Reject for this release**: outside the approved bounded workflow; adds file-storage, malware and privacy risks | none | n/a |
| CR-07 | Discussion | Export the daily summary as CSV for the director | Change request | n/a | **Defer** (maintenance backlog, priority 3) | none | n/a |
| Q-08 | UAT-01 observation | "Who is Ari Accounts?" (a software ticket routed to the accounts agent) | Question/training | n/a | Expected: no software specialist exists, so the least-loaded active agent is used (Week 13 rule). Add to the user guide; office to decide on a software specialist. | Documentation | n/a |

## 3. Traceability (finding → change → test → evidence)

| Finding | Code | Automated test | Evidence |
|---|---|---|---|
| UAT-F01 | `frontend/lib/screens/ticket_list_screen.dart` (`_fetch`, `_loadMore`) | Flutter UT-01; PHPUnit `test_uat_f01_list_returns_paging_metadata` | `uat/retest/UAT-07.jpg` |
| UAT-F02 | `TicketController@index` (`q`), list search field | UT-02; `test_uat_f02_*` (3) | `uat/retest/UAT-07.jpg` |
| UAT-F03 | `ticket_detail_screen.dart` (Escalated chip) | (retest) | `uat/retest/UAT-08.jpg` |
| UAT-F04 | `models/ticket.dart` `historyLabel()` | UT-04 | `uat/retest/UAT-08.jpg` |
| CR-05 | `TicketResource` (notes), list tile `staff` | UT-03; `test_uat_f03_*` | screenshot `ui-03` |
| DOC-W17-01 | `IntegrationTicketController@store` | `IntegrationSignatureTest`; contract check | `03-openapi-contract-check.txt` |

## 4. Stakeholder sign-off sheet (to be completed at the session)

| Scenario | Tester (name/role) | Result | Time | Comment |
|---|---|---|---|---|
| UAT-01 … UAT-12 | | | | |

| Finding | Decision by supervisor (fix / defer / reject) | Initials |
|---|---|---|
| UAT-F01 … Q-08 | | |

Acceptance decision: ☐ Accept ☐ Conditional accept ☐ Reject   Name: ______________________   Date: __________
