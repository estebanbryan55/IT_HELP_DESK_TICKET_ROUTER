#!/usr/bin/env bash
# Week 18: environment check 15 minutes before the final demonstration.
# Every line prints PASS/FAIL; the exit code is the number of failures.
#
#   bash tools/demo-preflight.sh            (API on :8018, web build served on :5018)
# Run "php artisan helpdesk:demo-reset" first. No secret or token is printed.
set -u
HERE="$(cd "$(dirname "$0")/.." && pwd)"
API=http://127.0.0.1:8018/api/v1
WEB=http://localhost:5018/
FAILS=0
ok() { echo "PASS  $1"; }
bad() { echo "FAIL  $1"; FAILS=$((FAILS + 1)); }
check() { if eval "$2" >/dev/null 2>&1; then ok "$1"; else bad "$1"; fi; }
json() { php -r '$j=json_decode(stream_get_contents(STDIN),true); foreach(explode(".",$argv[1]) as $k){$j=$j[$k]??null;} echo is_scalar($j)?$j:json_encode($j);' "$1"; }

echo "=== Demo preflight   $(date -Iseconds)"
echo "--- Tools"
check "PHP 8.4 available ($(php -r 'echo PHP_VERSION;'))" "php -r 'exit(version_compare(PHP_VERSION, \"8.4\", \">=\") ? 0 : 1);'"
check "Node available ($(node --version))" "node --version"
check "Flutter release build present (frontend/build/web/main.dart.js)" "test -f '$HERE/frontend/build/web/main.dart.js'"
check "Build points at the demo API (:8018)" "grep -q '127.0.0.1:8018' '$HERE/frontend/build/web/main.dart.js'"

echo "--- Services"
check "API liveness 200" "curl -sf $API/health/live"
H=$(curl -s "$API/health")
[ "$(echo "$H" | json status)" = ok ] && ok "Readiness ok" || bad "Readiness ok (got: $(echo "$H" | json status))"
[ "$(echo "$H" | json release)" = "2026.12.08-final" ] && ok "Release label 2026.12.08-final" || bad "Release label (got: $(echo "$H" | json release))"
[ "$(echo "$H" | json checks.scheduler)" = ok ] && ok "Scheduler heartbeat ok" || bad "Scheduler heartbeat (start: php artisan schedule:work)"
check "Web app served on :5018" "curl -sf $WEB"

echo "--- Accounts (lab password from the README)"
for email in student@example.test employee@example.test agent.network@example.test supervisor@example.test; do
  T=$(curl -s -X POST "$API/auth/login" -H 'Accept: application/json' -H 'Content-Type: application/json' \
      -d "{\"email\":\"$email\",\"password\":\"Demo-Pass-2026!\"}" | json token)
  if [ -n "$T" ]; then ok "Login $email"; curl -s -o /dev/null -X POST "$API/auth/logout" -H "Authorization: Bearer $T" -H 'Accept: application/json'; else bad "Login $email"; fi
done

echo "--- Demo starting state (php artisan helpdesk:demo-reset)"
DB="$HERE/backend/database/database.sqlite"
q() { php -r '$d=new PDO("sqlite:".$argv[1]); echo $d->query($argv[2])->fetchColumn();' "$DB" "$1"; }
[ "$(q "select count(*) from tickets")" -gt 20 ] && ok "More than one page of tickets ($(q "select count(*) from tickets"))" || bad "More than one page of tickets"
[ "$(q "select count(*) from tickets where id=1 and sla_breached_at is not null")" = 1 ] && ok "Wi-Fi ticket escalated" || bad "Wi-Fi ticket escalated"
[ "$(q "select count(*) from tickets where subject='Printer jam in Registrar' and status='resolved'")" = 1 ] && ok "Printer ticket waiting for confirmation" || bad "Printer ticket waiting for confirmation"
[ "$(q "select count(*) from notification_outbox where status='dead_letter'")" -ge 1 ] && ok "Dead letter ready for the supervisor" || bad "Dead letter ready"

echo "--- Fallback (if the live demo fails)"
check "Fallback walkthrough (evidence/demo-fallback/index.html)" "test -f '$HERE/evidence/demo-fallback/index.html'"
check "Fallback screenshots (>= 10)" "[ \$(ls '$HERE/evidence/demo-fallback/'*.jpg 2>/dev/null | wc -l) -ge 10 ]"
check "Evidence map present" "test -f '$HERE/docs/evidence-map.md'"

echo "=== $FAILS failure(s)"
exit $FAILS
