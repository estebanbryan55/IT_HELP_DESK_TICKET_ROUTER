# Week 17 Architecture Alternatives and Final Recommendation (Topic 4, Activity 2)

## 1. Context that decides the architecture

* **One office**: about 300 requesters, 3 agents, 1 supervisor. About 40 tickets a day; peak about 20 people active at once (Week 16 model).
* **Data:** ticket text, a contact number and room access notes (encrypted at rest, Week 14). The university must keep **ownership and location** of this data.
* **People:** the office has general IT staff, not a dedicated developer or DevOps team. Maintenance must be possible with PHP/Laravel skills and a runbook.
* **Budget:** campus server or VM, no paid SaaS subscription approved.
* **Integrations:** a signed email gateway (inbound) and a mail/SMS relay (outbound notifications).

## 2. Alternatives

| | A. Laravel monolith + Flutter Web + scheduler/outbox (**current**) | B. Laravel API + Redis queue workers + separate notification service | C. Hosted SaaS help desk configured for the office |
|---|---|---|---|
| Shape | One API process pool, one database, `schedule:run` for SLA scan/dispatch/summary; transactional outbox table | API, Redis, N queue workers, a notification microservice with its own store; events between them | Vendor platform; email-to-ticket, built-in SLA rules; SSO |
| Moving parts | PHP-FPM, DB, cron | PHP-FPM, DB, Redis, workers (supervisor), notification service, its monitoring | Vendor account, SSO configuration |
| Reliability | Outbox + bounded retries + dead letter (tested); single DB is a single point | Better isolation; a slow relay never touches API workers; more failure modes (queue loss, poison messages) | Vendor SLA; outages are out of our control |
| Security | Controls proven Weeks 14–16 (Sanctum, RBAC, HMAC, encryption, safe errors) | Same, plus inter-service authentication and Redis hardening | Vendor controls; data is processed off-campus; contracts and DPA needed |
| Cost | Existing VM | VM + Redis + more ops time | Per-agent licence per month |
| Skills | PHP/Laravel only | Queues, Redis, process supervision, distributed tracing | Configuration only |
| Change impact | Moderate: new features go in one codebase | High extensibility: add consumers without touching the API | Limited to vendor features |
| Data ownership | Full (university DB) | Full | Vendor-hosted |

## 3. Weighted scoring (`tools/score-alternatives.py`, evidence 06)

| Criterion | Weight | A | B | C | Reason for the scores |
|---|---|---|---|---|---|
| Complexity (lower is better) | 15 | 4 | 2 | 5 | B adds Redis, workers and a second service; C has nothing to run |
| Reliability | 15 | 4 | 5 | 4 | A's outbox and retries are proven under load (Week 16), but there is one DB; B isolates the relay; C depends on the vendor |
| Security | 15 | 4 | 4 | 3 | A and B share the proven controls; C needs a DPA and sends data off-campus |
| Cost | 10 | 5 | 3 | 2 | |
| Skills fit (office IT staff) | 15 | 4 | 2 | 5 | |
| Change impact / extensibility | 10 | 3 | 5 | 2 | |
| Data ownership | 10 | 5 | 5 | 1 | |
| Supportability | 10 | 4 | 3 | 4 | A has a runbook, health checks and one deployable |
| **Weighted total** | 100 | **4.10** | 3.55 | 3.45 | |

## 4. Sensitivity of the recommendation

| Test | Result |
|---|---|
| Move 10 weight points between any two criteria (56 cases) | **A wins in all 56** |
| Cost-first office | A (4.30) |
| Data-protection-first | A (4.25) |
| Minimal IT staff | A (4.06), C close (4.00) |
| **Growth: campus-wide within 2 years** (reliability and extensibility 25 each) | **B (4.03) beats A (3.88)** |
| Every A score 1 point too optimistic | B wins |
| Every B and C score 1 point too pessimistic | B wins (4.20 vs C 4.15 vs A 4.10) |

**Interpretation.** A is robust to reasonable disagreement about *weights*. It is **not** robust to a change of *context* (campus-wide growth) or to a systematic error in our own scores. The most uncertain scores are A's reliability (one SQLite/MySQL database) and skills fit. These two scores therefore become explicit review triggers.

## 5. Recommendation and recorded trade-offs

**Keep architecture A for the pilot and the first year.** It fits one office, it uses skills the office has, it keeps data on campus, and its reliability mechanisms (outbox, bounded retries, dead letter, liveness/readiness, rollback) are **already demonstrated** rather than planned.

Trade-offs accepted with A:

* The single database is a shared point of failure, and write contention was measured in Week 16. Mitigation: MySQL/MariaDB with backups (pilot condition); the IMMEDIATE-transaction and alert-cap fixes.
* Notification sending shares the scheduler with the SLA scan. Mitigation: per-run time budget and pauses (PERF-03/04).
* Extending to other offices means changes in one codebase.

**Review triggers (move towards B):** more than one office, or more than about 60 concurrent users; dispatcher runs regularly hitting the 40 s budget; the relay requiring push/webhooks. The migration path is incremental: the outbox table is already the hand-off point. Replacing `dispatch-notifications` with a queue consumer changes no API contract.

**Why not C now:** data ownership (score 1) and the absence of an approved budget; also, the course requires a demonstrable integration that the student builds and defends.

## 6. Final architecture (as built, Week 17)

See `docs/data-model.svg` (entities) and `docs/deployment-monitoring-diagram.svg` (deployment, automation and monitoring; unchanged since Week 16). The only Week 17 changes are list paging metadata use, search (`q`) inside the role scope, the escalation flag on the ticket page, plain-language history, and a consistent 422 shape for the gateway.
