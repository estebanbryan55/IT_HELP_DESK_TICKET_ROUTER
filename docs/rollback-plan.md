# Rollback and Recovery Plan (from Week 16, part of the Week 17 handover)

## 1. Rollback triggers (decided before the release)

Roll back release N to N-1 when **any** of these holds within 30 minutes after a release:

| Trigger | Measured by |
|---|---|
| `/health` is not 200, or reports the wrong `release`, after the deploy | `tools/deploy.sh` step 7 (automatic) |
| p95 latency > 800 ms for 10 minutes under normal use | `/ops/metrics` alert |
| Server error rate > 2% for 5 minutes | `/ops/metrics` alert |
| A core workflow step fails in the smoke test: login, list, submit, assign, resolve, confirm | operator smoke test (UAT script, Week 17) |
| Data integrity check differs from expectations (duplicates, missing audit events) | `php tools/db-integrity.php` |

The **help desk supervisor** is told before a planned rollback. The **lab/IT operator** decides and executes it. The developer is informed with the correlation ids of the failing requests.

## 2. Rollback options (fastest first)

| Option | When | Steps | Data effect | Rehearsed time |
|---|---|---|---|---|
| **A. Code-only** | Migration was additive (true for Week 16) | Switch the served code to release N-1 and restart PHP | None. New columns and tables are ignored by N-1. | see `evidence/04-rollback-rehearsal.txt` (R3) |
| **B. Schema rollback** | The new schema itself causes the problem | `php artisan migrate:rollback --step=1`, then serve N-1 | Week 16-only data (outbox, job runs, summaries, SLA flags) is dropped; tickets are kept | R4 |
| **C. Restore backup** | Data is damaged | Stop the API, copy `storage/backups/db-<stamp>.sqlite` back, verify the checksum, start N-1 | **Every write after the backup is lost (RPO = time since backup)** | R5 |

After any rollback: re-run `db-integrity.php`, run the smoke test, keep the failing release's logs, and write a short post-incident note (what happened, why, what changes). Roll forward only after the fix has passed the tests and the performance run (R6 shows roll-forward works).

## 3. Compatible data changes (rule for future releases)

* Releases only **add** nullable columns, tables, or indexes. Renames and drops happen in a later release, after the code that used the old structure is gone (expand, then contract).
* Every migration has a working `down()`, exercised in the rehearsal.
* Backups are taken by `deploy.sh` before migrations. Restores are tested; a backup that was never restored is not trusted.

## 4. Degraded operation

| Dependency down | What still works | What users see |
|---|---|---|
| Database | `/health/live` | Safe 503 message with a reference id; Flutter "Try again" (Week 15) |
| Notification relay | Everything; messages wait in the outbox and retry up to 4 times, then dead-letter | Nothing until the supervisor reviews dead letters |
| Scheduler stopped | All user actions | No SLA alerts or notifications; `/health` warns `scheduler: stale` |
| Email gateway (inbound) | Web submission | Gateway receives 5xx/timeout and must retry (bounded, Week 15 DEF-08) |
