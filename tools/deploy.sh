#!/usr/bin/env bash
# Week 17 repeatable release procedure (Topic 4). One command instead of
# undocumented manual steps. Lab version for one machine; the same steps map to
# a CI job on a real server (see docs/deployment-evaluation.md).
#
#   bash tools/deploy.sh 2026.11.24-w16 [--skip-tests]
#
# Steps (each stops the release on failure):
#   1 preflight   secret/config scan, backend tests (unless --skip-tests)
#   2 backup      copy the SQLite file, record SHA-256 in storage/backups/
#   3 down        maintenance mode (API answers 503 + Retry-After)
#   4 migrate     php artisan migrate --force (additive migrations only)
#   5 build       config/route/event caches with the release label
#   6 up          leave maintenance mode
#   7 verify      /health must be 200 and report the new release label
#  on failure after step 3: migrate:rollback --step=<new migrations>, restore caches, up
set -uo pipefail
RELEASE="${1:?usage: deploy.sh <release-label> [--skip-tests]}"
SKIP_TESTS="${2:-}"
cd "$(dirname "$0")/../backend"
BASE="${DEPLOY_HEALTH_URL:-http://127.0.0.1:8017/api/v1/health}"
LOG="storage/logs/deploy.log"
mkdir -p storage/backups
say() { echo "[$(date +%H:%M:%S)] $*" | tee -a "$LOG"; }
fail() { say "FAILED: $*"; exit 1; }

say "=== deploy $RELEASE"
say "1 preflight"
bash ../tools/secret-scan.sh >/dev/null 2>&1 || fail "secret/config scan"
if [ "$SKIP_TESTS" != "--skip-tests" ]; then
  php artisan optimize:clear >/dev/null # tests must not run against the previous release's cached config
  php artisan test >/dev/null 2>&1 || fail "backend tests"
fi

say "2 backup"
DB=$(php -r 'require "vendor/autoload.php"; $app = require "bootstrap/app.php"; $app->make(Illuminate\Contracts\Console\Kernel::class)->bootstrap(); echo config("database.connections.sqlite.database");')
STAMP=$(date +%Y%m%d-%H%M%S)
cp "$DB" "storage/backups/db-$STAMP.sqlite" || fail "backup copy"
echo "backup sha256 $(sha256sum "storage/backups/db-$STAMP.sqlite" | cut -c1-16)…" >> "$LOG"
BEFORE=$(php artisan migrate:status 2>/dev/null | grep -c Ran)

say "3 down"
php artisan down --retry=30 >/dev/null

rollback() {
  say "rolling back: $1"
  AFTER=$(php artisan migrate:status 2>/dev/null | grep -c Ran)
  STEPS=$((AFTER - BEFORE))
  [ "$STEPS" -gt 0 ] && php artisan migrate:rollback --step=$STEPS --force >/dev/null
  php artisan optimize:clear >/dev/null
  php artisan up >/dev/null
  fail "$1 (rolled back $STEPS migration(s); backup storage/backups/db-$STAMP.sqlite)"
}

say "4 migrate"
php artisan migrate --force >/dev/null 2>&1 || rollback "migration"

say "5 build caches"
sed -i -E "s/^APP_RELEASE=.*/APP_RELEASE=$RELEASE/" .env
php artisan config:cache >/dev/null && php artisan route:cache >/dev/null && php artisan event:cache >/dev/null || rollback "cache build"

say "6 up"
php artisan up >/dev/null

say "7 verify"
for i in 1 2 3 4 5; do
  BODY=$(curl -s "$BASE")
  CODE=$(curl -s -o /dev/null -w '%{http_code}' "$BASE")
  if [ "$CODE" = 200 ] && echo "$BODY" | grep -q "\"release\":\"$RELEASE\""; then
    say "health 200, release $RELEASE: deployed"
    exit 0
  fi
  sleep 2
done
rollback "health check did not report release $RELEASE (HTTP $CODE)"
