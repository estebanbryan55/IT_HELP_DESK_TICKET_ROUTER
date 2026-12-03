"""Builds evidence/Week18_Project16_IT_Help_Desk_Ticket_Router_Report.docx
(final examination, demonstration and technical defense) from the Week 18 evidence.

    python tools/build-week18-report.py
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from report_lib import Report  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
EV = ROOT / 'evidence'
SS = EV / 'screenshots'
FB = EV / 'demo-fallback'
OUT = EV / 'Week18_Project16_IT_Help_Desk_Ticket_Router_Report.docx'
rehearsal = json.loads((FB / 'rehearsal.json').read_text(encoding='utf8'))
uat = json.loads((EV / 'uat' / 'final-results.json').read_text(encoding='utf8'))

rpt = Report('PFEBSIT 002 · Project 16 IT Help Desk Ticket Router · Week 18 Final')
rpt.cover([
    ('PFEBSIT 002 Integrative Programming and Technologies 2', 12, False),
    ('Week 18: Final Examination, Demonstration and Technical Defense', 21, True),
    ('E3 · Final solution, evidence map, demonstration, portfolio, viva and reflection', 12, False),
    ('Project 16: IT Help Desk Ticket Router', 16, True),
    ('Flutter Web client with a Laravel 13 backend API · release 2026.12.08-final', 11, False),
    ('', 11, False),
    ('Student: ______________________   ID: ____________   Section: ________', 11, False),
    ('University of La Salette, Inc. · College of Information Technology · December 2026', 10, False),
])

# 1 ------------------------------------------------------------------------------------------
rpt.h1('1. Final Solution Summary')
rpt.p('The IT Help Desk Ticket Router lets students and employees report IT problems, routes each ticket automatically to the right support agent, watches SLA times, escalates late tickets to the supervisor, and closes the loop with the requester\'s confirmation. Notifications use a transactional outbox with bounded retries and a supervised dead-letter queue. The solution was developed continuously from Week 13 to Week 18, and each week added evidence for one assessment.')
rpt.table(['Week', 'Assessment', 'Result carried into the final solution'], [
    ['13', 'SA7 automation', 'workflow boundary, trigger decisions, retry/recovery policy (re-implemented and re-tested in Laravel in W16)'],
    ['14', 'SA8 + IA5 security', 'Sanctum tokens, RBAC, HTTPS, HMAC gateway, encryption at rest, redacted logs'],
    ['15', 'IA6 testing', 'traceability, 10 defects fixed (BOLA 404, idempotency, 409, safe 503, …), regression suites'],
    ['16', 'Deployment evaluation', 'workload models, 7 measured runs, 5 performance fixes, monitoring, rehearsed rollback, conditional readiness'],
    ['17', 'SA9 + AS3', 'UAT plan and dry run (10/12 → 12/12), complete OpenAPI (50/50 conforming), alternatives with sensitivity, handover'],
    ['18', 'E3', 'evidence map, demo tooling and fallback, defense and viva preparation, red-team review, final verification'],
], widths=[1.3, 3.4, 11.3], size=9)
rpt.h2('1.1 Final verification (this release)')
rpt.table(['Check', 'Result', 'Evidence'], [
    ['Backend tests', '98/98 (375 assertions)', '01-phpunit-final.txt'],
    ['Flutter analyze / tests', 'clean / 28/28', '03-flutter-tests.txt'],
    ['OpenAPI lint, coverage, live contract', '20/20 operations; all responses conform', '04-openapi-contract-check.txt'],
    ['UAT dry run', f"{uat['passed']}/{uat['total']}", 'uat/final-results.md'],
    ['Demo preflight', '20/20 PASS', '02-demo-preflight.txt'],
    ['Demo rehearsal', f"{len(rehearsal['steps'])}/{len(rehearsal['steps'])} steps, {rehearsal['total_seconds']} s automated", 'demo-fallback/'],
    ['Access control live check', '404, generic body', '06-demo-access-check.txt'],
    ['Secret/config scan', 'clean', '05-secret-and-config-scan.txt'],
], widths=[5.2, 5.4, 5.4], size=9)

# 2 ------------------------------------------------------------------------------------------
rpt.h1('2. Course Synthesis and Evidence Map (Topic 1)')
rpt.p('`docs/evidence-map.md` links every assessment requirement, common scope requirement and minimum deliverable to the file that proves it, rated ● demonstrated, ◐ demonstrated with a limitation, ○ missing. Building the map revealed gaps **before** the review; they are listed with actions rather than hidden.')
rpt.table(['Assessment', 'Strongest evidence', 'Strength'], [
    ['SA7', 'W13 report and run log; W16 notification failure N1–N4 (recovered transient, dead-lettered permanent)', '●'],
    ['SA8 + IA5', 'W14 adverse cases, gateway simulator, data-flow diagram', '●'],
    ['IA6', 'W15 traceability matrix, defect log, before/after regression', '●'],
    ['W16 milestone', 'workload model, perf runs, runbook, rollback rehearsal, readiness decision', '◐ one laptop, single trials'],
    ['SA9 + AS3', 'UAT plan and findings, OpenAPI check, alternatives, maintenance plan', '◐ no stakeholder sign-off yet'],
    ['E3', 'demo script, rehearsal and fallback, defense notes, viva prep', '● prepared; ◐ reflection to be personalised'],
], widths=[3, 10, 3], size=9)
rpt.table(['Gap found by the map', 'Action'], [
    ['UAT not signed by a stakeholder', 'labelled everywhere; sign-off sheet ready'],
    ['W13 automation came from an earlier backend', 'cited together with the W16 re-implementation and tests'],
    ['Performance from one laptop', 'rated ◐; readiness stays conditional'],
    ['Reflection must be the student\'s words', 'template + evidence notes; student completes it'],
    ['MySQL never run', 'pilot condition M1; never claimed'],
], widths=[7, 9], size=9)

# 3 ------------------------------------------------------------------------------------------
rpt.h1('3. Technical Demonstration Design (Topic 2)')
rpt.p(f"The demonstration (`docs/demo-script.md`) shows the system working rather than slides: a 12-minute narrative with controlled data, environment checks, role windows, success criteria per step, a **prepared failure and recovery**, and a fallback. The automated rehearsal of the same story took **{rehearsal['total_seconds']} s** without narration, which leaves about 9 minutes for explanation.")
rpt.table(['#', 'Step', 'Automated time (s)'], [[s['n'], s['title'], s['seconds']] for s in rehearsal['steps']], widths=[1, 12, 3], size=9)
rpt.h2('3.1 Controlled starting state and environment checks')
rpt.bullets([
    '`php artisan helpdesk:demo-reset` builds the documented state in about 5 s: 33 tickets (more than one page), an escalated Wi-Fi ticket, a printer ticket waiting for confirmation, and one dead letter. It is tested (3 tests, including "refuses production") and can be rerun mid-demo after a mistake.',
    '`tools/demo-preflight.sh` checks tools, liveness, readiness, release label, scheduler, logins for 4 roles, the demo state and the fallback files: **20/20 PASS**.',
    '`tools/demo-access-check.sh` shows the 404 access-control rule live without displaying any token.',
])
rpt.image(SS / 'test-02-demo-preflight.jpg', 'Figure 1. Demo preflight (evidence 02).', 12.5)
rpt.h2('3.2 Recovery plan and fallback')
rpt.table(['Problem', 'Recovery'], [
    ['wrong click or state', 'demo-reset (5 s), sign in again, continue'],
    ['login rate limit', 'prepared role windows; limit resets in 1 min'],
    ['web app or API will not start', 'restart the process; the preflight shows what is missing'],
    ['laptop or projector failure', '**fallback:** `evidence/demo-fallback/index.html`, the 13 recorded steps with the same narration, offline'],
], widths=[5, 11], size=9)
for n, cap in [(3, 'Figure 2. Step 3: ticket submitted with validation and an Idempotency-Key.'),
               (4, 'Figure 3. Step 4: rule-based routing in the same request (network specialist).'),
               (7, 'Figure 4. Step 7: requester confirms; append-only history.'),
               (9, 'Figure 5. Step 9: Operations: readiness, metrics, jobs, dead letter.'),
               (11, 'Figure 6. Step 11: prepared failure (database outage): safe message with reference.'),
               (13, 'Figure 7. Step 13: one correlation id across log lines (ticket and outbox rows).')]:
    rpt.image(FB / f'{n:02d}.jpg', cap, 14)

# 4 ------------------------------------------------------------------------------------------
rpt.h1('4. Architecture and Security Defense (Topic 3)')
rpt.p('`docs/defense-notes.md` explains boundaries, data flow, trust assumptions and failure handling. It gives 13 decisions, each with the rejected alternative, the reason, the evidence and the residual risk. A summary follows.')
rpt.table(['Decision', 'Alternative rejected', 'Evidence', 'Residual risk'], [
    ['Laravel monolith + Flutter Web', 'queue/microservices; SaaS', 'W17 scoring 4.10 vs 3.55/3.45; robust to weight shifts', 'growth favours queues'],
    ['Transactional outbox + bounded retries + dead letter', 'send in request; infinite retries', 'OPS-01..05, 14; W16 evidence 05', 'at-least-once delivery'],
    ['404 for others\' tickets; role scope before search', '403; global search', 'DEF-01, UAT-10, W17 search tests', 'none known'],
    ['Server-side idempotency', 'client-side only', 'DEF-02; 0 duplicates under spike', '409 if a key is reused with another body'],
    ['HMAC + timestamp + nonce gateway', 'static API key', 'W14 tests', 'shared secret protection'],
    ['Encryption at rest for confidential fields', 'none / full-DB', 'ProtectedDataTest', 'APP_KEY compromise'],
    ['Liveness ≠ readiness', 'one health check', 'OPS-11/12', 'cache depends on the DB'],
    ['IMMEDIATE transactions; alert cap', 'defaults', 'W16 perf report (3.4% → 0%)', 'SQLite-specific'],
], widths=[4.3, 3.2, 4.8, 3.7], size=8.5)
rpt.image(SS / 'diagram-02-deployment-monitoring.jpg', 'Figure 8. Deployment, automation and monitoring view with trust boundaries and tested failure paths.', 16.5)
rpt.image(SS / 'test-06-demo-access-check.jpg', 'Figure 9. Live access-control check (evidence 06).', 12)

# 5 ------------------------------------------------------------------------------------------
rpt.h1('5. Independent Technical Viva Preparation (Topic 4)')
rpt.p('`docs/viva-prep.md` prepares the student to answer from implementation evidence: code-to-behaviour traces (submit, SLA decision, delivery and give-up, access scope, encryption, signature, health), hypothetical failure diagnoses, interpretation of test evidence (including why the first lock fix failed), and practice questions. Uncertainty is answered with a verification step, not a guess.')
rpt.table(['Viva prompt', 'Where the answer is grounded'], [
    ['Trace "Submit ticket" end to end', 'new_ticket_screen.dart → StoreTicketRequest → TicketController@store → TicketRouter::open()'],
    ['Diagnose "agents get no emails"', '/health notifications/scheduler → Operations dead letters → job_runs'],
    ['Interpret p95 = 95 ms', 'what it means (20 users, staging-like, one laptop) and what it does not (MySQL, endurance)'],
    ['Individual work', 'artifact list and live-change offer in reflection-and-handover.md §2'],
], widths=[5.5, 10.5], size=9)

# 6 ------------------------------------------------------------------------------------------
rpt.h1('6. Activity 1: Red-Team Review of the Evidence Map and Demo Plan')
rpt.p('No peer team was assigned for this individual project, so a structured self red-team challenged each claim: is it supported, is a test missing, is ownership clear, is there a recovery gap? This is weaker than an independent peer review, and that is recorded as a limitation.')
rpt.table(['Challenge', 'Finding', 'Change'], [
    ['"UAT passed 12/12"', 'unsupported: dry run', 'reworded everywhere; rated ◐'],
    ['"Performance is fine"', 'overgeneralised', 'always cited with conditions'],
    ['"Automation done in W13"', 'not in the final backend', 'cite the W16 re-implementation'],
    ['Live access-control step', 'no safe executable step', 'demo-access-check.sh'],
    ['Restart after a mistake', 'recovery gap', 'demo-reset command (tested)'],
    ['Fallback', 'did not match the story', 'demo-rehearsal.mjs → fallback index'],
    ['Environment on the day', 'no checklist', 'demo-preflight.sh'],
    ['"Logs show everything"', 'no concrete example', 'step 13 correlation id'],
    ['Individual contribution', 'weak', 'artifact list + live-change offer'],
    ['Limits in the demo', 'risk of overstating', 'step 15 states them aloud'],
    ['Login rate limit in the demo', 'possible lockout', 'role windows + recovery row'],
    ['Alert owners', 'already in the runbook', 'no change'],
], widths=[4.6, 4.4, 7], size=8.5)

# 7 ------------------------------------------------------------------------------------------
rpt.h1('7. Activity 2: Timed Mock Defense')
rpt.p('Four timed parts of 2 minutes each (`docs/mock-defense.md`) with prepared answers to rehearse aloud:')
rpt.numbered([
    '**Trade-off:** transactional outbox vs sending in the request (consistency and resilience vs at-least-once delivery and up to a minute of delay; evidence OPS-01..05, W16 evidence 05).',
    '**Failure diagnosis:** "agents stopped getting notifications": health → dead letters → error code → fix → Retry → confirm in /ops/jobs.',
    '**Evidence interpretation:** the breach-storm chart: chunking alone 10 s / 3 errors; with the cap 609 ms / 0 errors; single trial, SQLite, 3 minutes.',
    '**Residual risk:** single database never run on MySQL; mitigation and next step M1.',
])

# 8 ------------------------------------------------------------------------------------------
rpt.h1('8. Final UAT Run and Product State')
rpt.image(SS / 'uat-01-final.jpg', 'Figure 10. Final UAT dry run on release 2026.12.08-final.', 16)
rpt.image(SS / 'diagram-01-data-model.jpg', 'Figure 11. Final data model.', 16)

# 9 ------------------------------------------------------------------------------------------
rpt.h1('9. Reflection, Handover and Next Steps (Topic 5)')
rpt.p('*The reflection is personal and must be written by the student (`docs/reflection-and-handover.md` provides prompts and evidence-based notes, not answers to copy).*', italic=True)
rpt.table(['Outcome', 'Status'], [
    ['Bounded workflow end to end', 'achieved (rehearsal 13/13, UAT dry run 12/12)'],
    ['Automation with bounded retries and manual handling', 'achieved'],
    ['Security controls tested, residual risk stated', 'achieved'],
    ['Performance and deployment evaluation with a conditional decision', 'achieved with limits'],
    ['Stakeholder acceptance', '**not yet**'],
    ['Production authorisation', '**not claimed**'],
], widths=[9, 7], size=9)
rpt.p('**Responsible transition.** The final folder (code, docs, tools), the API contract, the runbooks, the maintenance plan (backlog M1–M7) and the evidence map are handed over. Production use, real personal data and connection to university systems are **not** authorised by this handover. A maintainer\'s first 30 days: MySQL migration and workload re-run (M1), CI (M2), uptime monitor (M3), a stakeholder UAT session with sign-off, then a supervised pilot under the Week 16 conditions.')
rpt.p('**Ethical responsibilities.** Fictional data only. Notifications carry no ticket text or contact details. Confidential fields are encrypted. Limits are stated wherever results are cited, and AI assistance is acknowledged.')

# 10 -----------------------------------------------------------------------------------------
rpt.h1('10. Known Limitations and Residual Risks')
rpt.bullets([
    'SQLite in the lab; MySQL/MariaDB target never run or measured.',
    'No endurance test; capacity above 20 concurrent users unknown.',
    'UAT is a facilitated dry run; stakeholder sign-off pending.',
    'Notifications on the log driver; no approved relay.',
    'No CI pipeline or external uptime monitor.',
    'All measurements from one laptop, single trials.',
    'Self red-team instead of an independent peer review.',
])

# 11 -----------------------------------------------------------------------------------------
rpt.h1('11. References')
rpt.bullets([
    'OWASP Foundation. (2021). Application Security Verification Standard 4.0.3. https://owasp.org/www-project-application-security-verification-standard/',
    'OpenAPI Initiative. (2024). OpenAPI Specification 3.1.1. https://spec.openapis.org/oas/v3.1.1.html',
    'Microsoft. (2026). Azure Architecture Center. https://learn.microsoft.com/azure/architecture/',
    'Google. (2016). Site Reliability Engineering. https://sre.google/sre-book/table-of-contents/',
    'Shukla, A. (2025). Exploring the integration of APIs in microservices for scalable application development. JRTCSE, 13(1), 23–30.',
    'AI assistance acknowledgement: code, scripts and drafts were prepared with an AI coding assistant (Claude) under the student\'s direction. All tests, measurements and rehearsals were run on the lab machine.',
])

rpt.h1('Appendix A. Evidence Index and Reproduction')
rpt.table(['File', 'Content'], [
    ['01-phpunit-final.txt', 'backend tests 98/98'], ['02-demo-preflight.txt', 'preflight 20/20'], ['03-flutter-tests.txt', 'analyze + 28/28'],
    ['04-openapi-contract-check.txt', 'OpenAPI check'], ['05-secret-and-config-scan.txt', 'secret scan'], ['06-demo-access-check.txt', 'live 404 check'],
    ['uat/', 'final UAT run'], ['demo-fallback/', 'rehearsal + fallback walkthrough'], ['../docs/evidence-map.md', 'Weeks 13–18 map'],
], widths=[6, 10])
rpt.code('''cd backend && php artisan helpdesk:demo-reset && php artisan serve --port=8018
php artisan schedule:work                       # second terminal
node tools/serve-web.mjs 5018                   # release build (flutter build web …8018)
bash tools/demo-preflight.sh                    # must show 0 failures
node tools/demo-rehearsal.mjs                   # timed rehearsal + fallback
python tools/openapi-check.py && node tools/uat-run.mjs final
python tools/build-week18-report.py''')
for f, cap in [('test-01-phpunit-final.jpg', 'Figure A1. Final backend tests.'), ('test-04-openapi-contract-check.jpg', 'Figure A2. Final OpenAPI check.')]:
    rpt.image(SS / f, cap, 13)

rpt.save(OUT)
print('wrote', OUT)
