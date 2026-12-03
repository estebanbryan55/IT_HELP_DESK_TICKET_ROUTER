# Week 16 Deployment Configuration and Environment Evaluation (Topic 4, Activity 2)

## 1. Environments compared

Both environments run on the same lab laptop with the **same code, database file, `.env` secrets, and data**. Only the deployment settings differ. The A-versus-B difference is therefore caused by deployment configuration, not by code.

| Setting | A: Development (lab) | B: Staging-like | Production target (not built) |
|---|---|---|---|
| Entry point | `php artisan serve --port=8016` | `tools/env-b.sh start 4` → `tools/lb.mjs :8026` → 4 × `php -S` | nginx (TLS) → php-fpm pool |
| PHP processes serving requests | 1 | 4 | sized to CPU cores |
| OPcache | **off** (CLI default) | on, `validate_timestamps=0` | on |
| Config / route / event cache | none (read every request) | `config:cache`, `route:cache`, `event:cache` | same, built by the deploy script |
| `APP_ENV` / `APP_DEBUG` | `local` / `false` | `staging` / `false` | `production` / `false` |
| `LOG_LEVEL` | `info` | `warning` | `warning`, `LOG_STACK=daily` |
| `REQUIRE_HTTPS` | `false` (localhost only) | `false` (localhost only) | **`true`** (Week 14 control) |
| Database | SQLite file | same SQLite file | MySQL/MariaDB (managed, backed up) |
| Cache / rate-limit store | `database` | `database` | Redis or `database` on MySQL |
| Scheduler | `php artisan schedule:work` | same | cron `* * * * * php artisan schedule:run` |
| Notification driver | `log` | `log` | `http` to the approved relay |
| Secrets | `backend/.env` (git-ignored) | same file | injected by the host's secret store; never in the repository |

## 2. Configuration sources and secret injection

| Source | Contains | Committed? |
|---|---|---|
| `backend/.env.example` | Every key with safe example values, Week 16 keys documented | yes |
| `backend/.env` | `APP_KEY`, `INTEGRATION_HMAC_KEYS`, local ports | **no** (git-ignored; `tools/secret-scan.sh` checks this) |
| `config/*.php` | Defaults only, read from `env()` | yes |
| `bootstrap/cache/config.php` | Built at deploy time from the environment | no (build artifact) |
| Flutter `--dart-define=API_BASE_URL` | Public API URL only. A Flutter Web build is readable by anyone. | build parameter |

For Week 16 the email-gateway HMAC key was **rotated** to a new key id (`gw-2026b`). The Week 15 key remains only in the Week 15 folder's local `.env`. This shows that a key can be replaced through configuration alone, with no code change.

## 3. Release procedure (`tools/deploy.sh`)

| Step | Command | Fails safe by |
|---|---|---|
| 1 Preflight | secret scan + `php artisan test` | stopping before any change |
| 2 Backup | copy the SQLite file and record a short SHA-256 in `storage/logs/deploy.log` | n/a |
| 3 Maintenance | `php artisan down --retry=30` | API answers 503 + Retry-After (users see the Week 15 safe message) |
| 4 Migrate | `php artisan migrate --force` | on error: `migrate:rollback --step=<new>` and `up` |
| 5 Build | set `APP_RELEASE`, build the config/route/event caches | same rollback |
| 6 Up | `php artisan up` | n/a |
| 7 Verify | `/health` must be 200 **and** report the new `release` | same rollback, then the release stops with an error |

Migrations for this release are **additive**: two new nullable columns, one index, and three new tables. The Week 15 code still runs on the migrated schema, so the fastest rollback is code-only. This is proven in `evidence/04-rollback-rehearsal.txt`, step R3.

## 4. Tabletop review of an incomplete release package (Activity 2)

The review used the release package as it stood at the start of Week 16: the Week 15 folder plus a zip of the code. Each finding is tied to evidence and to the change made.

| # | Finding | Class | Evidence | Action in Week 16 |
|---|---|---|---|---|
| T1 | No release procedure. Steps lived in the README and the developer's memory. | **Blocker** | Week 15 README "Run locally" only | `tools/deploy.sh` (7 steps, automatic rollback) |
| T2 | No backup before migrations | **Blocker** | none existed | deploy step 2; rehearsal R1 and R5 |
| T3 | No rollback was ever tried | **Blocker** | none | `tools/rollback-rehearsal.sh`, evidence 04 |
| T4 | Development server used for every demonstration (1 process, no OPcache) | **Blocker for any shared use** | Env A results: peak p95 ≈ 9 s | Env B settings documented. Production needs php-fpm. |
| T5 | Health had readiness only, so a database outage could make a platform restart a healthy process | Conditional | Week 15 `/health` | `/health/live` added; OPS-11 and OPS-12 |
| T6 | No metrics, so "is it slow?" could not be answered | Conditional | n/a | `perf.log`, `Server-Timing`, `/ops/metrics`, Operations screen |
| T7 | Automation from Week 13 was missing from the Laravel backend after the Week 14 rewrite | **Blocker** (scope) | Week 15 `routes/console.php` held only nonce pruning | SLA monitor, outbox, summary, scheduler re-added and tested (OPS-01 to OPS-15) |
| T8 | SQLite with default journal mode under concurrent writers | Conditional | `database is locked` in the Env A and B runs | PERF-02 fix (see the performance report) |
| T9 | Release not identifiable from outside | Minor | n/a | `APP_RELEASE` shown by `/health` |
| T10 | `LOG_LEVEL=debug` in the lab `.env` | Minor | Week 15 `.env` | `info` (lab), `warning` (staging) |
| T11 | Same HMAC key reused across releases | Minor | Week 15 `.env` | Rotated to `gw-2026b` |
| T12 | MySQL/MariaDB target never tested | Conditional, **open** | n/a | Recorded as a limitation; first task for the maintainer |

## 5. Prioritised improvement plan

| Priority | Item | Effort | Risk if skipped |
|---|---|---|---|
| 1 | Run on php-fpm + nginx with OPcache and HTTPS (Env B settings) | 1 day | Unusable under peak (measured) |
| 2 | Move to MySQL/MariaDB with daily backups and one tested restore | 1–2 days | Locking and backup gaps of a single SQLite file |
| 3 | External uptime monitor on `/health/live` and `/health` with an owner rota | 0.5 day | Outages noticed only by users |
| 4 | Run `deploy.sh` from CI after the tests (no manual deploys) | 1 day | Undocumented manual changes |
| 5 | Endurance test (4–8 h) and a k6 scenario in CI | 1 day | Slow leaks unknown |
