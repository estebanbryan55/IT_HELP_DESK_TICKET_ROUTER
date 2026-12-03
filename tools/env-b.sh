#!/usr/bin/env bash
# Week 16 environment B ("staging-like") on one Windows lab machine (Git Bash).
#
#   bash tools/env-b.sh start [workers]   # default 4 workers on :8131.. behind the proxy on :8026
#   bash tools/env-b.sh stop
#
# Differences from environment A (php artisan serve on :8016):
#   * APP_ENV=staging, LOG_LEVEL=warning, config/route/event caches built
#   * OPcache on, timestamps not revalidated (code is immutable per release)
#   * N PHP processes behind tools/lb.mjs (stands in for nginx + php-fpm)
# Same code, same database file, same .env secrets: only deployment settings differ.
set -euo pipefail
cd "$(dirname "$0")/../backend"
ACTION="${1:-start}"
WORKERS="${2:-4}"
LB_PORT=8026
FIRST=8131
SERVER_PHP="vendor/laravel/framework/src/Illuminate/Foundation/resources/server.php"
PIDS=../tools/.env-b.pids

stop_port() {
  powershell -NoProfile -Command "Get-NetTCPConnection -LocalPort $1 -State Listen -ErrorAction SilentlyContinue | ForEach-Object { Stop-Process -Id \$_.OwningProcess -Force -ErrorAction SilentlyContinue }" || true
}

if [ "$ACTION" = "stop" ]; then
  stop_port $LB_PORT
  for i in $(seq 0 15); do stop_port $((FIRST + i)); done
  php artisan optimize:clear >/dev/null
  rm -f "$PIDS"
  echo "environment B stopped, caches cleared"
  exit 0
fi

# Build the release caches with staging values (environment variables override .env while caching).
APP_ENV=staging LOG_LEVEL=warning php artisan config:cache >/dev/null
php artisan route:cache >/dev/null
php artisan event:cache >/dev/null

OPCACHE=(-d zend_extension=opcache -d opcache.enable_cli=1 -d opcache.validate_timestamps=0
         -d opcache.memory_consumption=128 -d opcache.max_accelerated_files=20000)
for i in $(seq 0 $((WORKERS - 1))); do
  port=$((FIRST + i))
  (cd public && PHP_CLI_SERVER_WORKERS=1 php "${OPCACHE[@]}" -S 127.0.0.1:$port "../$SERVER_PHP" >/dev/null 2>&1 &)
done
ports=$(seq -s ' ' $FIRST $((FIRST + WORKERS - 1)))
(node ../tools/lb.mjs $LB_PORT $ports >/dev/null 2>&1 &)
until curl -s -o /dev/null "http://127.0.0.1:$LB_PORT/api/v1/health/live"; do sleep 0.3; done
echo "environment B: http://127.0.0.1:$LB_PORT -> $WORKERS PHP workers ($ports), opcache on, caches built"
