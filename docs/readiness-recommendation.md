# Week 16 Conditional Readiness Recommendation (Topic 5)

**To:** Help desk supervisor (partner office), the person authorised to accept. **Copy:** course instructor.
**Release evaluated:** `2026.11.24-w16` (Week 16 folder). **Date:** 2 December 2026.

## Recommendation

> **Conditionally ready for a supervised pilot** with one office (≤ 20 people at a time), **only** on the environment-B deployment settings (PHP-FPM or several PHP workers, OPcache, cached configuration, HTTPS) and with the conditions below met. **Not ready for production or campus-wide use.** This is a student prototype evaluated on a single laptop with fictional data.

## Evidence for (what was demonstrated)

| Area | Evidence | Result |
|---|---|---|
| Ordinary hour (10 users) | `perf/envB-fix2` ordinary | p95 71 ms (target ≤ 500), 0.23% errors (one request, before the PERF-04/05 fixes) |
| Peak (20 users) | `perf/envB-fix3`, `perf/envB-fix4-storm` | p95 85–95 ms (target ≤ 1,000), 0 errors, about 19 req/s |
| Spike (no think time) | `perf/envB-fix3` spike | 0 errors, no duplicate tickets, `/health` 200 after the burst; p95 1.3 s (degrades gracefully) |
| Background jobs under load | `perf/envB-fix4-storm` | First-run alert storm: 0 errors, worst bucket 609 ms |
| Failure handling | `05-notification-failure.txt`, `06-failure-injection-week16.txt` | Relay outage retried and recovered; permanent rejection dead-lettered and handled by the supervisor; database outage: safe 503, readiness 503, liveness 200 |
| Monitoring | `/health`, `/health/live`, `/ops/metrics`, Operations screen, `monitoring-runbook.md` | Every signal has an owner and a first action; alerts verified |
| Deployment and rollback | `tools/deploy.sh`, `04-rollback-rehearsal.txt` | Code-only rollback 10.6 s; schema rollback 7.0 s; restore 3.8 s with matching checksum; roll-forward 6.8 s |
| Regression | `01-phpunit-week16.txt`, `08-flutter-tests.txt` | 90/90 backend, 24/24 Flutter |
| Secrets | `09-secret-and-config-scan.txt` | No secrets or tokens outside `.env`; HMAC key rotated |

## Conditions (must be met before the pilot)

1. Deploy behind HTTPS on PHP-FPM (or several workers) with OPcache and `deploy.sh`. **Never `php artisan serve`:** it measured p95 9.2 s at peak.
2. Run the scheduler as a service (cron or Task Scheduler) and monitor `/health` with an external checker; owner: lab/IT operator.
3. Take a daily backup and complete one restore test on the pilot server.
4. Use the `http` notification driver only with an approved relay. Until then, keep `log` and inform users that notifications are visible in the app only.
5. The supervisor reviews dead-letter notifications daily (Operations screen).

## Known limitations and residual risks

| Risk | Likelihood | Impact | Mitigation / follow-up |
|---|---|---|---|
| SQLite single-writer limits under heavier load | Medium above 20 users | Slow or failed writes | Move to MySQL/MariaDB (planned target) and re-run the same workload |
| No endurance test (hours) | Unknown | Slow leaks, log growth | 4–8 h soak before wider use |
| Single laptop measurements (tool and server share the CPU) | n/a | Numbers are indicative only | Repeat on the pilot server |
| Spike p95 above 1 s | Low (needs everyone acting at once) | Slow but correct | Add workers; capacity plan |
| Metrics come from one instance only | Low for the pilot | Partial view if scaled out | OpenTelemetry collector later |
| No real users have tested this release yet | n/a | Usability unknown | **Week 17 UAT** |

## Decision record

| Option | Decision |
|---|---|
| Go to production now | Rejected: the evidence covers 20 users on one laptop with fictional data |
| Supervised pilot under the conditions above | **Recommended** |
| No-go | Not justified: thresholds were met in environment B, failures are handled safely, rollback is rehearsed |

Accepted by: ______________________ (help desk supervisor)    Date: ____________
