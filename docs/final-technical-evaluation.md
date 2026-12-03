# Week 17 Final Technical Evaluation (Topic 3)

The evidence for each quality attribute comes from Weeks 13–17. **Gaps** are listed next to the evidence: "no failure was observed" is not proof of safety.

| Attribute | What was demonstrated | Evidence (week · file) | Gap / not demonstrated |
|---|---|---|---|
| **Interoperability** | OpenAPI 3.1 covers all 20 routes; 50 live requests across all 20 operations conform to the documented status codes and schemas. The signed email gateway works, and tampered messages are rejected. Flutter Web uses only documented endpoints. | W17 `03-openapi-contract-check.txt`; W14/15 gateway tests | No external consumer has used the spec; the real relay/gateway vendors are not integrated |
| **Access control** | Role scope on every list (search included); 404 for others' tickets; 403 for role actions; supervisor-only ops API; token abilities per role | W15 BOLA tests; W17 `test_uat_f02_requester_search_never_*`, UAT-10; W16 OPS-13 | No independent penetration test |
| **Secure exchange** | HTTPS enforcement (426), HSTS, HMAC-SHA256 with timestamp + nonce, key rotation through configuration (gw-2026b), encrypted contact/access fields, redacted logs | W14 report; W15 tests; W16 key rotation; W16/17 secret scans | Real certificates and the TLS configuration of the pilot server are not yet verified |
| **Reliability** | Transactional outbox, bounded retries (4, backoff + jitter), dead letter with manual handling, recovery of interrupted sends, idempotent ticket submission, safe 503s, liveness vs readiness | W16 OPS-01..15, `05-notification-failure.txt`, `06-failure-injection`; W15 DEF-02/04 | Single database; no failover |
| **Performance** | Environment B: peak (20 users) p95 85–95 ms with 0 errors; spike degrades without errors; alert storm bounded | W16 `perf/envB-fix3`, `envB-fix4-storm` | One laptop, one trial per run; no endurance run; MySQL not measured. Week 17 changes (search) not load-tested; the query is index-assisted for reference prefixes only. |
| **Usability** | 12/12 UAT scenarios pass in the retest; validation agrees between client and server; plain-language history; 375 px layout | W17 `uat/retest-results.md`, UT-01..04; W15/16 Flutter tests | **No real stakeholder session yet** (dry run only); no accessibility audit with a screen reader |
| **Maintainability** | 95 backend + 28 Flutter tests; one codebase; ADRs per week; scripts for every evidence item; README, handover and maintenance plan | W17 `01-phpunit-week17.txt`, `02-flutter-tests.txt`, `maintenance-plan.md` | No CI pipeline yet (scripts are run by hand) |
| **Operational readiness** | Repeatable deploy with automatic rollback; rehearsed rollback and restore; monitoring runbook with owners; conditional readiness decision | W16 `deploy.sh`, `04-rollback-rehearsal.txt`, `monitoring-runbook.md`, `readiness-recommendation.md` | External uptime monitor and backup schedule on the pilot server are still to be set up (pilot conditions) |

## Conclusion

The bounded workflow is **functionally complete and verified for one office under controlled conditions**. The recommendation stays **conditional**, as in Week 16: a supervised pilot on environment-B settings, after the stakeholder UAT sign-off and the five pilot conditions. Production or campus-wide use is not supported by this evidence.
