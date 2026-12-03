# Week 18 Architecture and Security Defense Notes (Topic 3)

Each decision lists the alternative, why it was rejected, the evidence, and the residual risk, so the defense rests on evidence rather than preference.

## 1. Boundaries and data flow

* **Actors:** requester (student/employee), agent, supervisor, the email gateway (machine), and the notification relay (machine). The approval authority is the help desk supervisor.
* **Trust boundaries:** browser (untrusted) → API (trusted) → database; gateway → API (authenticated by HMAC); API → relay (outbound, minimal data). Diagram: `docs/deployment-monitoring-diagram.svg`.
* **Data:** ticket subject and description (internal); contact number and room access note (**confidential**, encrypted at rest, decrypted only for the requester and the assigned staff); credentials (bcrypt hashes); tokens (SHA-256 hashes, 60 min expiry).
* **Workflow:** submit → route (same transaction) → work → resolve → confirm or reopen → close. SLA scan every 5 min, dispatcher every minute.

## 2. Decisions to defend

| # | Decision | Alternative rejected | Why | Evidence | Residual risk |
|---|---|---|---|---|---|
| D1 | **Laravel monolith + Flutter Web** | microservices with a queue (B), SaaS (C) | fits one office, the skills available, data stays on campus; score 4.10 vs 3.55/3.45, robust to all weight shifts | `week17/docs/architecture-alternatives.md` | B becomes better with campus-wide growth (review trigger) |
| D2 | **Rule-based routing** (specialisation, then least open load) | round robin; manual triage only | predictable and explainable; supervisor can override | PHPUnit routing tests; UAT-01/06 | no specialist for software (Q-08): fallback to any agent |
| D3 | **Transactional outbox** for notifications | send inside the request; Laravel queue | a relay outage never fails or slows a user request; nothing lost if the process dies (lease recovery) | OPS-01..05, `week16/evidence/05-notification-failure.txt` | at-least-once delivery (relay must de-duplicate by Idempotency-Key) |
| D4 | **Bounded retries** (4, exponential backoff + jitter), dead letter for permanent failures | infinite retries; drop on failure | stops retry storms; a person decides what cannot be fixed automatically | OPS-02..04, OPS-14 | dead letters need daily review |
| D5 | **404 instead of 403** for others' tickets | 403 | no existence disclosure (OWASP API1 BOLA) | W15 DEF-01; UAT-10; demo step 5 | none known |
| D6 | **Server-side idempotency** (key + body hash + unique index) | client-side button disabling only | double clicks and network retries cannot create duplicates | W15 DEF-02; 0 duplicates under spike load (W16) | keys are per requester; a different body with the same key returns 409 |
| D7 | **HMAC-SHA256 + timestamp + nonce** for the gateway | API key in header; mutual TLS | integrity and authenticity of each message, replay protection, rotation through config | W14 tests, `week14/evidence/02-gateway-simulator.txt` | shared secret must be protected at both ends |
| D8 | **Encryption at rest** for contact/access fields only | full-database encryption; none | protects the confidential fields without blocking queries on others | W14 ProtectedDataTest | `APP_KEY` compromise reveals them; key rotation requires re-encryption |
| D9 | **Token in memory** in Flutter | localStorage | XSS cannot read a stored token; reload signs out | W14 design, ST-05 | usability cost (re-login after reload) |
| D10 | **Liveness separate from readiness** | one health endpoint | a DB outage must not cause restarts; LB stops routing on readiness | OPS-11/12 | readiness depends on the database cache store |
| D11 | **SQLite IMMEDIATE transactions + WAL** (lab) | default deferred transactions | measured: 3.4% → 0.06% errors at peak | `week16/docs/performance-report.md` §3 | SQLite-specific; MySQL must be re-measured |
| D12 | **Alert cap per SLA scan** | raise all alerts at once | first-run storm blocked users (10 s p95 bucket) → 0 errors with the cap | `envB-fix4-storm` | backlog alerts arrive over several runs |
| D13 | **Search inside the role scope** | global search filtered later | cannot widen access | `test_uat_f02_requester_search_never_*` | `LIKE '%term%'` cost at scale |

## 3. Security controls and how each was verified

| Control | Verified by |
|---|---|
| Authentication (expiring hashed tokens, generic login errors, rate limit 5/min) | AuthenticationTest (10 tests) |
| Authorisation (role abilities, policy, row scope, 404 rule) | TicketAuthorizationTest, Week15Hardening DEF-01, Week17 search tests, UAT-10 |
| Input validation (server rules = OpenAPI = Flutter validators) | 422 tests; OpenAPI contract 50/50; UAT-02 |
| Transport (HTTPS required outside local, HSTS, security headers) | TransportSecurityTest |
| Secure exchange (HMAC, nonce, tolerance) | IntegrationSignatureTest, IntegrationContractTest |
| Data protection (encryption at rest, masking, minimal notifications, redacted logs) | ProtectedDataTest, RedactSensitiveDataTest, OPS-01, secret scans |
| Safe errors (no SQL/paths/stack traces, correlation id) | DependencyFailureTest, failure-injection runs W15–W17 |
| Secrets management (.env only, rotation) | secret scans; HMAC key rotated in W16 |

## 4. Failure handling summary

Database down → 503 + Retry-After + correlation id, readiness 503, liveness 200, users recover with Try again · relay down → retry with backoff, then sent · relay rejects → dead letter, supervisor Retry/Dismiss · gateway slow → 3 s timeout, 3 bounded attempts, exit 1 · lock contention → IMMEDIATE transactions wait up to 5 s · job overlap → skipped by lock · bad release → `deploy.sh` rolls back automatically; rehearsed code-only, schema and restore rollbacks.

## 5. Residual risks (state them before being asked)

1. Single database, never run on MySQL (pilot condition M1).
2. No endurance test; capacity above 20 users unknown.
3. UAT without real stakeholders yet.
4. No external monitoring or CI yet.
5. Measurements from one laptop, single trials.
6. `APP_KEY` and HMAC secret protection depends on the host.
