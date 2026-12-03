#!/usr/bin/env bash
# Week 16: one complete, repeatable measurement run for one environment.
#
#   bash tools/perf-run.sh <label> <base-url> [models]
#   e.g. bash tools/perf-run.sh envB-before http://127.0.0.1:8026/api/v1
#
# 1. resets the lab database to the identical starting state
#    (fresh seed + 16 load requesters + 6,000 fictional historic tickets)
# 2. integrity snapshot, empty perf.log
# 3. runs the workload models (tools/load-test.mjs)
# 4. captures /ops/metrics (server-side view of the same window), perf.log,
#    automation job runs, and a second integrity snapshot
# Output files go to evidence/perf/<label>-*.
set -u
LABEL="$1"; BASE="$2"; MODELS="${3:-baseline,ordinary,peak,spike}"
HERE="$(cd "$(dirname "$0")/.." && pwd)"
OUT="$HERE/evidence/perf"
mkdir -p "$OUT"
cd "$HERE/backend"

php artisan migrate:fresh --seed --force >/dev/null 2>&1
php artisan helpdesk:seed-workload --requesters=16 --tickets=6000 >/dev/null 2>&1
: > storage/logs/perf.log
php "$HERE/tools/db-integrity.php" > "$OUT/$LABEL-integrity-before.json"

# Optional: start an SLA scan N seconds into the run (breach storm during the peak window).
if [ -n "${TRIGGER_SLA_AT:-}" ]; then
  (sleep "$TRIGGER_SLA_AT"; php artisan helpdesk:run-job sla-scan --trigger=perf-test > "$OUT/$LABEL-triggered-sla-scan.txt" 2>&1) &
fi

node "$HERE/tools/load-test.mjs" --base "$BASE" --env "$LABEL" --models "$MODELS" \
  --out "$OUT/$LABEL-results.json" > "$OUT/$LABEL-summary.txt" 2> "$OUT/$LABEL-progress.txt"

TOK=$(curl -s -X POST "$BASE/auth/login" -H 'Accept: application/json' -H 'Content-Type: application/json' \
  -d '{"email":"supervisor@example.test","password":"Demo-Pass-2026!"}' | php -r 'echo json_decode(stream_get_contents(STDIN),true)["token"] ?? "";')
curl -s "$BASE/ops/metrics" -H "Authorization: Bearer $TOK" -H 'Accept: application/json' > "$OUT/$LABEL-ops-metrics.json"
curl -s "$BASE/ops/jobs" -H "Authorization: Bearer $TOK" -H 'Accept: application/json' > "$OUT/$LABEL-job-runs.json"
curl -s -o /dev/null -X POST "$BASE/auth/logout" -H "Authorization: Bearer $TOK" -H 'Accept: application/json'

cp storage/logs/perf.log "$OUT/$LABEL-perf.log"
php "$HERE/tools/db-integrity.php" > "$OUT/$LABEL-integrity-after.json"
grep -cE 'database is locked' storage/logs/laravel.log > "$OUT/$LABEL-locked-count.txt" || true
cat "$OUT/$LABEL-summary.txt"
