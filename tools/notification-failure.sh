#!/usr/bin/env bash
# Week 16 controlled failure (Hands-on Part 3): the notification relay fails.
#
#   bash tools/notification-failure.sh > ../evidence/<file>.txt
#
# Runs against a COPY of the lab database on a separate API instance (:8038)
# with NOTIFY_DRIVER=http pointing at tools/mock-notify-relay.php (:8037).
# Short retry delays (2-8 s) so the whole exercise takes about a minute.
#
# Predictions (written before the run, see docs/performance-report.md section 5):
#   N1 relay down (503): messages go to "retrying", attempts grow, users are not
#      affected (ticket API stays 2xx), /health stays 200.
#   N2 relay back: the next dispatch sends them; log says notification.sent_after_retry.
#   N3 relay rejects (422): no retry, status dead_letter after 1 attempt,
#      /health warns "need manual review", /ops/metrics raises an alert.
#   N4 supervisor fixes the cause and presses Retry: message is sent.
set -u
HERE="$(cd "$(dirname "$0")/.." && pwd)"
cd "$HERE/backend"
WORK=storage/rehearsal
mkdir -p "$WORK"
cp database/database.sqlite "$WORK/notify.sqlite"
export DB_DATABASE="$PWD/$WORK/notify.sqlite" REQUIRE_HTTPS=false NOTIFY_DRIVER=http \
  NOTIFY_GATEWAY_URL=http://127.0.0.1:8037/send NOTIFY_BASE_DELAY_MS=2000 NOTIFY_MAX_DELAY_MS=8000 NOTIFY_MAX_ATTEMPTS=4
API=http://127.0.0.1:8038/api/v1
SERVER_PHP="vendor/laravel/framework/src/Illuminate/Foundation/resources/server.php"
RELAY_MODE="$HERE/tools/.relay-mode"
rm -f "$HERE/tools/.relay.log"

stop_port() { powershell -NoProfile -Command "Get-NetTCPConnection -LocalPort $1 -State Listen -ErrorAction SilentlyContinue | ForEach-Object { Stop-Process -Id \$_.OwningProcess -Force -ErrorAction SilentlyContinue }" >/dev/null 2>&1 || true; }
mode() { echo "$1" > "$RELAY_MODE"; echo "  relay mode -> $1"; }
dispatch() { php artisan helpdesk:run-job dispatch-notifications --trigger=manual 2>&1 | sed 's/\x1b\[[0-9;]*m//g' | sed 's/^/  /'; }
outbox() { echo "  outbox: $(php "$HERE/tools/db-integrity.php" "$DB_DATABASE" | php -r '$j=json_decode(stream_get_contents(STDIN),true); echo json_encode($j["outbox_by_status"] ?? []);')"; }
json() { php -r '$j=json_decode(stream_get_contents(STDIN),true); $p=explode(".",$argv[1]); foreach($p as $k){$j=$j[$k]??null;} echo is_scalar($j)?$j:json_encode($j);' "$1"; }
login() { curl -s -X POST "$API/auth/login" -H 'Accept: application/json' -H 'Content-Type: application/json' -d "{\"email\":\"$1\",\"password\":\"Demo-Pass-2026!\"}" | json token; }

echo "=== Week 16 controlled failure: notification relay   $(date -Iseconds)"
stop_port 8037; stop_port 8038
(php -S 127.0.0.1:8037 "$HERE/tools/mock-notify-relay.php" >/dev/null 2>&1 &)
(cd public && php -S 127.0.0.1:8038 "../$SERVER_PHP" >/dev/null 2>&1 &)
until curl -s -o /dev/null "$API/health/live"; do sleep 0.3; done
php artisan helpdesk:run-job dispatch-notifications >/dev/null 2>&1 # deliver the backlog first (relay ok)
mode ok; dispatch; outbox
echo

echo "--- N1 relay down (503). A requester submits a ticket."
mode down
TOK=$(login student@example.test)
CODE=$(curl -s -o /dev/null -w '%{http_code}' -X POST "$API/tickets" -H "Authorization: Bearer $TOK" -H 'Accept: application/json' \
  -H 'Content-Type: application/json' -H "Idempotency-Key: notify-n1-$(date +%s)" \
  -d '{"category":"network","subject":"Wi-Fi down in Room 204","description":"No wireless connection in Room 204 since 8 AM."}')
echo "  POST /tickets -> HTTP $CODE (user is not affected by the relay outage)"
dispatch; outbox
sleep 3; dispatch; outbox
echo "  GET /health -> $(curl -s -w ' [HTTP %{http_code}]' "$API/health")"
echo

echo "--- N2 relay recovers"
mode ok
sleep 8; dispatch; outbox
echo

echo "--- N3 relay rejects the message permanently (422), e.g. mailbox does not exist"
mode reject
ATOK=$(login agent.network@example.test)
TID=$(curl -s "$API/tickets" -H "Authorization: Bearer $ATOK" -H 'Accept: application/json' | json data.0.id)
CODE=$(curl -s -o /dev/null -w '%{http_code}' -X POST "$API/tickets/$TID/transition" -H "Authorization: Bearer $ATOK" \
  -H 'Accept: application/json' -H 'Content-Type: application/json' -d '{"status":"in_progress"}')
CODE2=$(curl -s -o /dev/null -w '%{http_code}' -X POST "$API/tickets/$TID/transition" -H "Authorization: Bearer $ATOK" \
  -H 'Accept: application/json' -H 'Content-Type: application/json' -d '{"status":"resolved","note":"Access point restarted."}')
echo "  agent moves ticket #$TID to in_progress -> HTTP $CODE, resolved -> HTTP $CODE2 (requester must be told)"
dispatch; outbox
echo "  GET /health -> $(curl -s -w ' [HTTP %{http_code}]' "$API/health")"
STOK=$(login supervisor@example.test)
echo "  GET /ops/metrics alerts -> $(curl -s "$API/ops/metrics" -H "Authorization: Bearer $STOK" -H 'Accept: application/json' | json alerts)"
MID=$(curl -s "$API/ops/notifications?status=dead_letter" -H "Authorization: Bearer $STOK" -H 'Accept: application/json' | json data.0.id)
echo "  dead letter #$MID: $(curl -s "$API/ops/notifications?status=dead_letter" -H "Authorization: Bearer $STOK" -H 'Accept: application/json' | json data.0)"
echo

echo "--- N4 supervisor corrects the cause, then presses Retry"
mode ok
echo "  POST /ops/notifications/$MID/retry -> $(curl -s -X POST "$API/ops/notifications/$MID/retry" -H "Authorization: Bearer $STOK" -H 'Accept: application/json' | json data.status)"
dispatch; outbox
echo "  GET /health -> $(curl -s -w ' [HTTP %{http_code}]' "$API/health")"
for t in "$TOK" "$ATOK" "$STOK"; do curl -s -o /dev/null -X POST "$API/auth/logout" -H "Authorization: Bearer $t" -H 'Accept: application/json'; done
echo
echo "--- relay request log (what the relay received)"
sed 's/^/  /' "$HERE/tools/.relay.log"
echo
echo "--- structured log lines for these messages (storage/logs/laravel.log)"
grep -E 'notification\.(retry_scheduled|sent_after_retry|dead_lettered|manual_retry)' storage/logs/laravel.log | tail -8 | cut -c1-330 | sed 's/^/  /'
stop_port 8037; stop_port 8038
rm -f "$RELAY_MODE"
echo "=== end"
