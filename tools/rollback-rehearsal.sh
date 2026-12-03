#!/usr/bin/env bash
# Week 16 rollback and recovery rehearsal (Topic 5). Git Bash on the lab PC.
#
#   bash tools/rollback-rehearsal.sh > ../evidence/<file>.txt
#
# Works on COPIES only: the Week 15 release (code + database) is copied into
# backend/storage/rehearsal/ first, so the ../week15 folder is only read, never
# written (no logs, no migrations there). The lab database is not touched.
#   N-1 = copy of ../week15/backend   (release 2026.11.17-w15)
#   N   =  ./backend                  (release 2026.11.24-w16)
#
# R1 backup        copy the DB file and record its SHA-256
# R2 deploy N      migrate with Week 16 code, start it, smoke test
# R3 rollback A    trigger fired -> run N-1 code against the migrated schema
#                  (possible because the Week 16 migration is additive)
# R4 rollback B    migrate:rollback --step=1, N-1 code again, data preserved
# R5 restore       restore the R1 backup; checksum must match; RPO shown
# R6 roll forward  migrate again with N, smoke test
set -u
HERE="$(cd "$(dirname "$0")/.." && pwd)"
N_DIR="$HERE/backend"
N1_SRC="$(cd "$HERE/../week15/backend" && pwd)"
WORK="$N_DIR/storage/rehearsal"
N1_DIR="$WORK/release-w15"
DB="$WORK/rehearsal.sqlite"
PORT=8036
BASE="http://127.0.0.1:$PORT/api/v1"
SERVER_PHP="vendor/laravel/framework/src/Illuminate/Foundation/resources/server.php"
export DB_DATABASE="$DB" REQUIRE_HTTPS=false

t0=$(date +%s.%N)
elapsed() { awk -v a="$1" -v b="$(date +%s.%N)" 'BEGIN { printf "%.1f s", b - a }'; }
stop_port() {
  powershell -NoProfile -Command "Get-NetTCPConnection -LocalPort $PORT -State Listen -ErrorAction SilentlyContinue | ForEach-Object { Stop-Process -Id \$_.OwningProcess -Force -ErrorAction SilentlyContinue }" >/dev/null 2>&1 || true
}
start_release() { # dir release-label
  stop_port
  (cd "$1/public" && APP_RELEASE="$2" php -S 127.0.0.1:$PORT "../$SERVER_PHP" >/dev/null 2>&1 &)
  until curl -s -o /dev/null "$BASE/../../up" 2>/dev/null; do sleep 0.3; done
}
health() { echo "  health: $(curl -s -w ' [HTTP %{http_code}]' "$BASE/health")"; }
login() { curl -s -X POST "$BASE/auth/login" -H 'Accept: application/json' -H 'Content-Type: application/json' \
  -d '{"email":"student@example.test","password":"Demo-Pass-2026!"}' | php -r '$j=json_decode(stream_get_contents(STDIN),true); echo $j["token"] ?? "";'; }
smoke() { # label
  local tok code list
  tok=$(login)
  [ -n "$tok" ] && echo "  login: ok (token not printed)" || echo "  login: FAILED"
  list=$(curl -s -o /dev/null -w '%{http_code}' "$BASE/tickets" -H "Authorization: Bearer $tok" -H 'Accept: application/json')
  echo "  GET /tickets: HTTP $list"
  code=$(curl -s -o /dev/null -w '%{http_code}' -X POST "$BASE/tickets" -H "Authorization: Bearer $tok" -H 'Accept: application/json' \
    -H 'Content-Type: application/json' -H "Idempotency-Key: rehearsal-$1-$(date +%s)" \
    -d "{\"category\":\"software\",\"subject\":\"Rehearsal ticket ($1)\",\"description\":\"Created during the rollback rehearsal to prove writes work.\"}")
  echo "  POST /tickets: HTTP $code"
  curl -s -o /dev/null -X POST "$BASE/auth/logout" -H "Authorization: Bearer $tok" -H 'Accept: application/json'
}
integrity() { echo "  integrity: $(php "$HERE/tools/db-integrity.php" "$DB" | php -r '$j=json_decode(stream_get_contents(STDIN),true); unset($j["outbox_by_status"]); echo json_encode($j);')"; }

echo "=== Week 16 rollback rehearsal   $(date -Iseconds)   PHP $(php -r 'echo PHP_VERSION;')"
echo "N-1: copy of $N1_SRC (in storage/rehearsal/release-w15)"
echo "N  : $N_DIR"
echo
rm -rf "$WORK" && mkdir -p "$N1_DIR"
# Copy the N-1 release (read-only use of ../week15); logs and caches are left behind.
tar -C "$N1_SRC" --exclude=./storage/logs/*.log --exclude=./bootstrap/cache/*.php --exclude=./.phpunit.result.cache -cf - . | tar -C "$N1_DIR" -xf -
cp "$N1_SRC/database/database.sqlite" "$DB"
echo "--- R0 starting state: copy of the Week 15 database, served by Week 15 code"
start_release "$N1_DIR" 2026.11.17-w15
health; integrity
echo

echo "--- R1 backup before the change"
s=$(date +%s.%N)
cp "$DB" "$WORK/backup-before-w16.sqlite"
SUM=$(sha256sum "$WORK/backup-before-w16.sqlite" | cut -c1-64)
echo "  backup: storage/rehearsal/backup-before-w16.sqlite  sha256=${SUM:0:16}...  ($(elapsed "$s"))"
echo

echo "--- R2 deploy release N (Week 16): maintenance mode, migrate, start, smoke test"
s=$(date +%s.%N)
stop_port
(cd "$N_DIR" && php artisan migrate --force 2>&1 | sed 's/\x1b\[[0-9;]*m//g' | grep -E 'DONE|FAIL|Nothing' | sed 's/^/  /')
start_release "$N_DIR" 2026.11.24-w16
health; smoke deploy-w16; integrity
echo "  deploy duration: $(elapsed "$s")"
echo

echo "--- R3 rollback trigger fired (simulated: p95 above threshold after release)"
echo "    Option A, code-only rollback: Week 15 code on the migrated (additive) schema"
s=$(date +%s.%N)
start_release "$N1_DIR" 2026.11.17-w15
health; smoke rollback-code-only; integrity
echo "  code-only rollback duration: $(elapsed "$s")"
echo

echo "--- R4 Option B, schema rollback: migrate:rollback --step=1, then Week 15 code"
s=$(date +%s.%N)
stop_port
(cd "$N_DIR" && php artisan migrate:rollback --step=1 --force 2>&1 | sed 's/\x1b\[[0-9;]*m//g' | grep -E 'DONE|FAIL' | sed 's/^/  /')
start_release "$N1_DIR" 2026.11.17-w15
health; smoke rollback-schema; integrity
echo "  schema rollback duration: $(elapsed "$s")"
echo

echo "--- R5 restore from the R1 backup (last-resort recovery)"
s=$(date +%s.%N)
stop_port
cp "$WORK/backup-before-w16.sqlite" "$DB"
NOW=$(sha256sum "$DB" | cut -c1-64)
[ "$NOW" = "$SUM" ] && echo "  checksum matches the backup: yes" || echo "  checksum matches the backup: NO"
start_release "$N1_DIR" 2026.11.17-w15
health; integrity
echo "  note: the tickets created in R2-R4 are gone. Restoring a backup loses every write after it (RPO = time since backup)."
echo "  restore duration: $(elapsed "$s")"
echo

echo "--- R6 roll forward again to release N"
s=$(date +%s.%N)
stop_port
(cd "$N_DIR" && php artisan migrate --force 2>&1 | sed 's/\x1b\[[0-9;]*m//g' | grep -E 'DONE|FAIL' | sed 's/^/  /')
start_release "$N_DIR" 2026.11.24-w16
health; smoke roll-forward; integrity
echo "  roll-forward duration: $(elapsed "$s")"
stop_port
rm -rf "$N1_DIR" # remove the temporary release copy; the rehearsal DB and backup stay for inspection
echo
echo "=== end (total $(elapsed "$t0"))"
