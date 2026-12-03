# Working on the IT Help Desk Ticket Router

Repository guidance for the maintainer (Topic 5). Read `README.md` first for setup.

## Layout

```
backend/            Laravel 13 API
  app/Http/Controllers/Api/   Auth, Ticket, Ops, Health, IntegrationTicket
  app/Services/               TicketRouter (routing + audit), SlaMonitor, NotificationOutbox,
                              RetryPolicy, SupportSummaryService, JobRunner, MessageSigner
  app/Http/Middleware/        CorrelationId, RequestMetrics, SecurityHeaders, RequireHttps,
                              VerifyIntegrationSignature, EnsureActiveUser
  app/Policies/TicketPolicy   who may do what (role, ownership, assignment)
  routes/api.php · routes/console.php (scheduler)
  tests/Feature               one file per concern / week (Week15Hardening, Week16Operations, Week17UatFixes, ...)
frontend/           Flutter Web client
  lib/api/api_client.dart     HTTP + error mapping (one place)
  lib/screens/                login, ticket list (search, paging), detail, new ticket, operations
  test/                       widget/state tests against a simulated API (MockClient)
docs/               OpenAPI, UAT, architecture, handover, runbooks
tools/              evidence and operations scripts (Node, Bash, Python, PHP)
```

## Rules that keep the system safe

1. **Never commit secrets.** `backend/.env` is git-ignored; add new keys to `.env.example` with a safe value and a comment. Run `bash tools/secret-scan.sh` before a release.
2. **Authorise on the server.** Visibility goes through `TicketController::authorizeVisible()` (404 for invisible tickets) and `TicketPolicy`. List queries are scoped by role *before* any filter or search.
3. **Wrong state = 409, wrong role = 403, invisible = 404, invalid = 422** with `{message, errors}`. Keep this contract; it is documented in `docs/openapi.yaml`.
4. **State changes go through `TicketRouter`**, so every change writes a `ticket_events` row and queues its notification in the same transaction.
5. **Notifications carry no ticket text or contact details**, only the reference and status.
6. **Logs:** use structured events (`ticket.created`, `notification.dead_lettered`, …). Never log passwords, tokens, keys or protected fields (`RedactSensitiveData` is a safety net, not a licence).
7. **Migrations are additive** (expand, then contract) and have a working `down()`.

## Before you open a pull request

| Check | Command |
|---|---|
| Backend tests | `cd backend && php artisan test` (stop environment B first: cached config) |
| Flutter analysis and tests | `cd frontend && flutter analyze && flutter test` |
| API contract (API running on :8018) | `python tools/openapi-check.py` |
| UAT smoke for UI changes | `node tools/uat-run.mjs smoke` (web build served on :5018) |
| Performance smoke for query or job changes | `bash tools/env-b.sh start 4 && bash tools/perf-run.sh smoke http://127.0.0.1:8028/api/v1 peak` |
| Secrets | `bash tools/secret-scan.sh` |

Commit messages: `area: what changed and why` (e.g. `tickets: add q search inside role scope (UAT-F02)`). Reference the finding or issue id.

## Coding style

* PHP: Laravel Pint defaults; small controllers, logic in services; comments explain *why*, citing the finding id (e.g. `// Week 15 DEF-03`).
* Dart: `flutter analyze` clean; block-bodied `setState`; user-facing errors come from `ApiException`, never from raw server text.
