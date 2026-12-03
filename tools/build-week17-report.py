"""Builds evidence/Week17_Project16_IT_Help_Desk_Ticket_Router_Report.docx
from the Week 17 evidence.

    python tools/build-week17-report.py
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from report_lib import Report  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
EV = ROOT / 'evidence'
SS = EV / 'screenshots'
OUT = EV / 'Week17_Project16_IT_Help_Desk_Ticket_Router_Report.docx'
before = json.loads((EV / 'uat' / 'before-fixes-results.json').read_text(encoding='utf8'))
after = json.loads((EV / 'uat' / 'retest-results.json').read_text(encoding='utf8'))

rpt = Report('PFEBSIT 002 · Project 16 IT Help Desk Ticket Router · Week 17')
rpt.cover([
    ('PFEBSIT 002 Integrative Programming and Technologies 2', 12, False),
    ('Week 17: UAT, Documentation and Evaluation', 22, True),
    ('SA9 Solution Evaluation · AS3 Advanced Technical Report', 12, False),
    ('Project 16: IT Help Desk Ticket Router', 16, True),
    ('Flutter Web client with a Laravel 13 backend API', 11, False),
    ('', 11, False),
    ('Student: ______________________   ID: ____________   Section: ________', 11, False),
    ('University of La Salette, Inc. · College of Information Technology · 2 December 2026', 10, False),
])

# 1 ---------------------------------------------------------------------------------------
rpt.h1('1. Week 17 Scope')
rpt.p('By Week 16 the help desk ticket router was functionally complete. Its performance, monitoring and recovery had been evaluated, with a conditional readiness recommendation. Week 17 asks whether it is **fit for the office\'s process**, documented well enough for an authorised maintainer, and evaluated honestly against alternatives. The deliverables are: a UAT plan with measurable criteria, a UAT run with findings, dispositions and a retest, complete OpenAPI documentation checked against the live API, a final technical evaluation, a scored architecture comparison, and a handover and maintenance plan.')
rpt.h2('1.1 Environment and data')
rpt.bullets([
    'Release `2026.12.01-w17` (Week 17 folder, built from Week 16). API on :8017, release web build on :5017. Windows 10 laptop, PHP 8.4.14, Flutter 3.47.8, Node 24.12, Python 3.14, headless Microsoft Edge.',
    'Fictional data reset before each run: 6 seeded accounts, 2 load requesters and 30 historic tickets (so lists exceed one page), one ticket past its SLA, one notification rejected by a mock relay.',
])
rpt.h2('1.2 How UAT was conducted (important limitation)')
rpt.p('No external stakeholders were available within the course schedule. UAT was therefore run as a **facilitated dry run**. The student facilitator ran the 12 scenario cards in the real browser build with a script (`tools/uat-run.mjs`) and verified every outcome in the database. Findings were also taken from reviewing each step\'s screenshot. The dispositions below are the facilitator\'s **proposals** under the acceptance rules. A sign-off sheet is prepared for the help desk supervisor to confirm them in a real session. This record does not claim stakeholder acceptance.')

# 2 ---------------------------------------------------------------------------------------
rpt.h1('2. UAT Scope, Roles and Acceptance Criteria (Topic 1, Activity 1)')
rpt.table(['Role', 'Responsibility'], [
    ['Help desk supervisor (acceptance authority)', 'approves the criteria, decides each finding, signs acceptance'],
    ['Requester testers (student, employee)', 'UAT-01, 02, 04, 05, 10, 11, 12'],
    ['Agent testers', 'UAT-03, 06'],
    ['Supervisor tester', 'UAT-06, 07, 08, 09'],
    ['Facilitator (student)', 'prepares data, reads the card, does not coach, records results and findings'],
    ['Instructor', 'accepts the evidence for grading'],
], widths=[6, 10])
rpt.h2('2.1 Vague statements rewritten as measurable criteria')
rpt.table(['#', 'Office said', 'Measurable criterion', 'Evidence'], [
    ['AC-1', '"Submitting should be easy."', 'valid ticket in ≤ 2 min, ≤ 6 interactions, reference shown', 'UAT-01'],
    ['AC-2', '"Tell people what they did wrong."', 'a message under each wrong field; no request sent', 'UAT-02 + ticket count'],
    ['AC-3', '"Go to the right person."', 'auto-assigned in the same request; requester sees who has it', 'UAT-01/06'],
    ['AC-4', '"Agents close the loop."', 'assigned → in progress → resolved with a note in ≤ 4 interactions; requester offered Confirm/Not fixed', 'UAT-03/04'],
    ['AC-5', '"Say it is not fixed."', 'back to in progress, agent notification queued', 'UAT-05 + outbox'],
    ['AC-6', '"Supervisors see everything."', 'any ticket, including older ones, found by reference in ≤ 30 s', 'UAT-07'],
    ['AC-7', '"Late tickets not forgotten."', 'Escalated on list **and** page; supervisor notified', 'UAT-08'],
    ['AC-8', '"If a message fails, someone knows."', 'listed for review; Retry or Dismiss with a note, recorded', 'UAT-09'],
    ['AC-9', '"No one sees others\' tickets."', '404 with no details; not listed', 'UAT-10'],
    ['AC-10', '"Down should not look broken."', 'plain message with reference; Try again works without signing in again', 'UAT-11'],
    ['AC-11', '"Works on a phone."', '375 px: submit without horizontal scrolling', 'UAT-12'],
], widths=[1.3, 4, 7.4, 3.3], size=8.5)
rpt.p('Thresholds: **Accept** when every High finding is fixed and retested, Medium findings are fixed or formally deferred, and ≥ 10/11 criteria pass. **Reject** on any open High finding, any exposure of another person\'s data, or data loss. Severity: High blocks the workflow or exposes data; Medium has a workaround; Low is cosmetic. Class: defect, change request, or question.')

# 3 ---------------------------------------------------------------------------------------
rpt.h1('3. Conducting UAT and Managing Findings (Topic 2)')
rpt.table(['Scenario', 'Criterion', 'Before', 'Retest', 'Observation (retest)'],
          [[b['id'] + ' ' + b['title'], b['criterion'], b['status'], a['status'], a['actual']] for b, a in zip(before['results'], after['results'])],
          widths=[4.8, 1.6, 1.4, 1.4, 6.8], size=8)
rpt.p(f"Result: **{before['passed']}/{before['total']}** before fixes, **{after['passed']}/{after['total']}** in the retest (same cards, same reset data, final build).")
rpt.image(SS / 'uat-01-before-vs-retest.jpg', 'Figure 1. UAT before fixes and retest (evidence/uat/*-results.json).', 16)
rpt.h2('3.1 Findings and dispositions')
rpt.table(['ID', 'Observation', 'Class / severity', 'Disposition', 'Retest'], [
    ['UAT-F01', 'Lists stop at the newest 20; the app never requested page 2. An older (even escalated) ticket was unreachable.', 'Defect / **High**', 'Fix: "Showing n of N" + Load more', 'UAT-07/08 Pass; UT-01'],
    ['UAT-F02', 'Finding one reference among many is too slow for AC-6', 'Change / Medium', 'Approve: `?q=` reference or subject, inside the role scope', 'found in 5 s; UT-02; 3 PHPUnit tests'],
    ['UAT-F03', 'Ticket page said only "SLA overdue"', 'Defect / Low', 'Fix: "Escalated" chip for staff', 'UAT-08 Pass'],
    ['UAT-F04', 'History read "Assigned → Assigned"', 'Change / Low', 'Fix: plain-language history', 'UT-04'],
    ['CR-05', 'Requesters saw internal "Escalated" wording and SLA notes', 'Question → change / Low', 'Requesters see "Overdue" and neutral history; notes hidden', 'UT-03, PHPUnit, ui-04/05'],
    ['DOC-W17-01', 'Gateway 422 lacked the documented `errors` object', 'Defect / Medium', 'Fix: one 422 shape', 'contract check 50/50'],
    ['CR-06', 'Attach photos to tickets', 'Change', '**Reject** this release (scope; storage, malware and privacy risk)', 'n/a'],
    ['CR-07', 'CSV export of the daily summary', 'Change', '**Defer** (backlog M7)', 'n/a'],
    ['Q-08', '"Why did a software ticket go to the accounts agent?"', 'Question', 'Expected (least-loaded fallback); user guide; office to decide on a software specialist', 'n/a'],
], widths=[1.8, 5, 2.6, 4.2, 2.4], size=8)
for f, cap in [('ui-01-list-showing-20-of-n-load-more.jpg', 'Figure 2. UAT-F01: count and Load more.'),
               ('ui-03-search-no-match.jpg', 'Figure 3. UAT-F02: search with a helpful empty state.'),
               ('ui-05-requester-history-plain-language-no-internal-notes.jpg', 'Figure 4. UAT-F04 + CR-05: the requester\'s view: plain history, neutral SLA wording, no internal notes.')]:
    rpt.image(SS / f, cap, 14.5)
rpt.p('**Security check of the new search (UAT-F02).** The search runs *after* the role scope, so it cannot widen access (PHPUnit `test_uat_f02_requester_search_never_returns_other_peoples_tickets`). Input is a bound parameter, `%` and `_` are escaped with an explicit `ESCAPE` clause, and length is limited to 60 (422 above).')

# 4 ---------------------------------------------------------------------------------------
rpt.h1('4. OpenAPI Documentation and Contract Verification (Topic 5)')
rpt.p('`docs/openapi.yaml` (OpenAPI 3.1) documents all 20 operations: request bodies with the same limits as the Laravel validators, every response code the code can return, reusable error responses, both security schemes (bearer tokens; HMAC for the gateway with the exact signature base string), and the cross-cutting conventions (correlation id, 404-not-403, 409 for state, 503 with Retry-After).')
rpt.table(['Check (`tools/openapi-check.py`)', 'Result'], [
    ['Lint: unique operationIds, summaries, tags, responses, resolvable $refs, declared path parameters', 'pass'],
    ['Coverage: `php artisan route:list --json` vs documented operations', '20 routes = 20 operations; none missing either way'],
    ['Live contract: 50 requests (success and error cases) over all 20 operations; status must be documented and the body must validate', '**50/50 conform**'],
    ['First run', '49/50: the gateway\'s "Requester is not registered." 422 lacked `errors`. Implementation fixed (DOC-W17-01) and the integration test tightened.'],
], widths=[10, 6])
rpt.image(SS / 'test-03-openapi-contract-check.jpg', 'Figure 5. OpenAPI lint, coverage and live contract check (evidence 03).', 14)

# 5 ---------------------------------------------------------------------------------------
rpt.h1('5. Final Technical Evaluation (Topic 3)')
rpt.table(['Attribute', 'Demonstrated', 'Gap'], [
    ['Interoperability', 'OpenAPI 20/20, 50/50 conforming responses; signed gateway', 'no external consumer has used the spec'],
    ['Access control', 'role scope incl. search; 404 for others; 403 for roles; supervisor-only ops', 'no independent penetration test'],
    ['Secure exchange', 'HTTPS enforcement, HSTS, HMAC + nonce + timestamp, key rotation, encryption at rest, redacted logs', 'pilot TLS configuration not verified'],
    ['Reliability', 'outbox, bounded retries, dead letter, recovery, idempotency, safe 503, liveness vs readiness; regression run (evidence 04)', 'single database'],
    ['Performance', 'W16: peak p95 85–95 ms, 0 errors at 20 users (staging-like)', 'one laptop, no endurance run; W17 search not load-tested'],
    ['Usability', 'UAT dry run 12/12; validation agrees; 375 px', '**no real stakeholder session yet**; no accessibility audit'],
    ['Maintainability', '95 + 28 tests; scripts for every evidence item; handover documents', 'no CI pipeline'],
    ['Operational readiness', 'deploy with rollback; rehearsed restore; runbook with owners', 'uptime monitor and backup schedule on the pilot server'],
], widths=[3, 8, 5], size=8.5)
rpt.p('The absence of observed failures is not treated as proof of safety: every row lists what was **not** demonstrated. The overall recommendation stays conditional (supervised pilot after the stakeholder sign-off and the Week 16 conditions).')
rpt.image(SS / 'test-04-failure-injection-regression.jpg', 'Figure 6. Regression of the failure behaviour on the Week 17 build (evidence 04).', 13)

# 6 ---------------------------------------------------------------------------------------
rpt.h1('6. Architecture Alternatives and Recommendation (Topic 4, Activity 2)')
rpt.table(['', 'A. Laravel monolith + Flutter + scheduler/outbox (current)', 'B. API + Redis queue workers + notification service', 'C. Hosted SaaS help desk'], [
    ['Moving parts', 'PHP-FPM, DB, cron', 'PHP-FPM, DB, Redis, workers, 2nd service', 'vendor account, SSO'],
    ['Reliability', 'proven outbox/retries; single DB', 'best isolation; more failure modes', 'vendor SLA'],
    ['Security', 'controls proven W14–16', 'same + inter-service auth', 'off-campus processing, DPA needed'],
    ['Skills / cost', 'PHP only / existing VM', 'queues, Redis, tracing / more ops', 'configuration / licence'],
    ['Data ownership', 'full', 'full', 'vendor-hosted'],
], widths=[2.4, 4.6, 4.6, 4.4], size=8.5)
rpt.table(['Criterion', 'Weight', 'A', 'B', 'C'], [
    ['Complexity (lower is better)', 15, 4, 2, 5], ['Reliability', 15, 4, 5, 4], ['Security', 15, 4, 4, 3], ['Cost', 10, 5, 3, 2],
    ['Skills fit', 15, 4, 2, 5], ['Change impact / extensibility', 10, 3, 5, 2], ['Data ownership', 10, 5, 5, 1], ['Supportability', 10, 4, 3, 4],
    ['**Weighted total**', 100, '**4.10**', '3.55', '3.45'],
], widths=[6, 2, 2, 2, 2], size=9)
rpt.h2('6.1 Sensitivity of the recommendation')
rpt.bullets([
    'Shifting 10 weight points between any two criteria (56 cases): **A wins all 56**.',
    'Stakeholder profiles: cost-first A 4.30; data-protection-first A 4.25; minimal IT staff A 4.06 (C 4.00, close); **growth (campus-wide in 2 years): B 4.03 beats A 3.88**.',
    'Score uncertainty: if every A score is one point too optimistic, or B/C one point too pessimistic, **B wins**.',
])
rpt.p('**Recommendation:** keep **A** for the pilot and the first year. It fits one office, uses skills the office has, keeps data on campus, and its reliability mechanisms are demonstrated, not planned. **Accepted trade-offs:** a single database (mitigated by MySQL + backups), and notifications sharing the scheduler (time budget and pauses). **Review triggers towards B:** more than one office or about 60 concurrent users, the dispatcher regularly hitting its 40 s budget, or push/webhook needs. The outbox table is already the hand-off point, so a queue consumer can replace the dispatcher without changing any API contract.')
rpt.image(SS / 'test-06-architecture-scoring.jpg', 'Figure 7. Scoring and sensitivity output (evidence 06).', 12.5)

# 7 ---------------------------------------------------------------------------------------
rpt.h1('7. Documentation, Handover and Maintenance (Topic 5)')
rpt.table(['Document', 'Purpose'], [
    ['README.md', 'what the system is, what changed, results, setup and reproduction'],
    ['CONTRIBUTING.md', 'repository layout, safety rules, pre-PR checks, commit and style conventions'],
    ['docs/openapi.yaml', 'API contract (checked by tools/openapi-check.py)'],
    ['docs/uat-plan.md, uat-scenarios.md, uat-findings.md', 'acceptance criteria, cards, findings, dispositions, sign-off sheet'],
    ['docs/final-technical-evaluation.md', 'evidence and gaps per quality attribute'],
    ['docs/architecture-alternatives.md', 'comparison, scoring, sensitivity, recommendation, review triggers'],
    ['docs/maintenance-plan.md', 'handover contents, configuration, data model, support contacts by role, maintenance tasks, change control, limitations, backlog, conditional handover statement'],
    ['docs/monitoring-runbook.md, rollback-plan.md', 'operations (carried over from Week 16)'],
    ['docs/data-model.svg, deployment-monitoring-diagram.svg', 'final diagrams'],
], widths=[6.5, 9.5], size=9)
rpt.image(SS / 'diagram-01-data-model.jpg', 'Figure 8. Final data model.', 16)
rpt.h2('7.1 Conditional handover statement')
rpt.p('**Demonstrated:** the complete bounded workflow, SLA escalation and reassignment, notification delivery with bounded retries and manual handling, role-based access control, protected exchange, safe failure, performance at 20 users on staging-like settings, repeatable deployment, and rehearsed rollback, all with fictional data on a lab machine. **Not demonstrated:** operation on university servers and MySQL, real notification delivery, multi-hour stability, stakeholder acceptance, external monitoring, and backups over time. The system is handed over as a **prototype ready for a supervised pilot** once the Week 16 conditions and backlog items M1–M3 are complete. It is **not authorised for production use**.')

# 8 ---------------------------------------------------------------------------------------
rpt.h1('8. Known Limitations and Maintenance Plan Summary')
rpt.bullets([
    'SQLite in the lab; MySQL/MariaDB never run (M1).',
    'No endurance test; capacity above 20 users unknown.',
    'UAT is a facilitated dry run; stakeholder session pending.',
    'Notifications on the log driver; no approved relay (M4).',
    'No CI pipeline (M2) or external uptime monitor (M3).',
    'Token in memory only: a reload signs the user out (a security choice).',
    'Subject search uses LIKE \'%term%\'; re-measure at growth.',
])
rpt.table(['Frequency', 'Task', 'Owner'], [
    ['Daily', 'review dead letters and escalated tickets; backup', 'supervisor; operator'],
    ['Weekly', 'health warnings, disk, log sizes', 'operator'],
    ['Monthly', 'test restore; dependency and security updates with tests + UAT smoke', 'operator; maintainer'],
    ['Each release', 'tests, OpenAPI check, load smoke, deploy.sh, 30 min watch', 'maintainer + operator'],
    ['Each term / yearly', 'SLA hours and specialisations; key rotation and retention review', 'supervisor; maintainer + security'],
], widths=[3, 9, 4], size=9)

# 9 ---------------------------------------------------------------------------------------
rpt.h1('9. Verification Evidence')
rpt.table(['Suite', 'Result'], [
    ['PHPUnit (backend)', '95/95 (5 new: UAT-F01, F02 ×3, F03)'],
    ['Flutter tests', '28/28 (4 new: UT-01..04)'],
    ['OpenAPI check', '20/20 operations, 50/50 responses'],
    ['UAT dry run', '10/12 → 12/12'],
    ['Failure regression', 'unchanged from Week 16'],
    ['Secret/config scan', 'clean'],
], widths=[6, 10])
rpt.image(SS / 'test-01-phpunit-week17.jpg', 'Figure 9. Backend tests (evidence 01).', 13)

# 10 --------------------------------------------------------------------------------------
rpt.h1('10. Reflection')
rpt.p('*To be completed by the student in their own words; notes below are drawn from the evidence.*', italic=True)
rpt.bullets([
    '**Greatest effect on reliability or security:** keeping the new search inside the role scope (UAT-F02). A convenient search that ran before the scope would have reopened the Week 15 BOLA problem, and a dedicated test now guards it.',
    '**Hardest failure to reproduce:** UAT-F01. It is invisible with seed data (2 tickets) and every automated test used small lists. It appeared only when the UAT data reproduced a realistic history. Improvement: always run UAT with more than one page of data.',
    '**What I can explain and modify independently:** e.g. `tools/openapi-check.py` and the `?q=` search in `TicketController@index`.',
    '**What a maintainer should verify next:** a real stakeholder UAT session and the MySQL migration. Both need people and infrastructure outside the current evidence.',
])

# 11 --------------------------------------------------------------------------------------
rpt.h1('11. References')
rpt.bullets([
    'OpenAPI Initiative. (2024). OpenAPI Specification 3.1.1. https://spec.openapis.org/oas/v3.1.1.html',
    'GitHub. (2026). About READMEs. https://docs.github.com/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-readmes',
    'OWASP Foundation. (2021). Application Security Verification Standard 4.0.3. https://owasp.org/www-project-application-security-verification-standard/',
    'OWASP Foundation. (2023). API Security Top 10: API1 Broken Object Level Authorization. https://owasp.org/API-Security/',
    'Geewax, J. J. (2021). API design patterns. Manning Publications.',
    'AI assistance acknowledgement: code, scripts and drafts were prepared with an AI coding assistant (Claude) under the student\'s direction. All tests and runs were executed on the lab machine.',
])

rpt.h1('Appendix A. Evidence Index and Reproduction')
rpt.table(['File', 'Content'], [
    ['01-phpunit-week17.txt', 'backend tests'], ['02-flutter-tests.txt', 'Flutter tests'], ['03-openapi-contract-check.txt', 'OpenAPI check'],
    ['04-failure-injection-regression.txt', 'failure regression'], ['05-secret-and-config-scan.txt', 'secret scan'],
    ['06-architecture-scoring.txt', 'scoring + sensitivity'], ['uat/', 'UAT runs (before, retest) with screenshots'], ['screenshots/', 'UI, diagrams, rendered output'],
], widths=[6, 10])
rpt.code('''cd backend && php artisan test
cd frontend && flutter test
python tools/openapi-check.py                 # API on :8017, fresh seed
node tools/serve-web.mjs 5017                 # release build
node tools/uat-run.mjs retest
python tools/score-alternatives.py
python tools/build-week17-report.py''')

rpt.save(OUT)
print('wrote', OUT)
