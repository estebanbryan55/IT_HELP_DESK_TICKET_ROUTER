#!/usr/bin/env bash
# Week 18 demo step 5: another requester asks for the newest ticket of a
# different requester. Expected: HTTP 404 with a generic body (not 403).
# Tokens are used in memory and never printed.
#   bash tools/demo-access-check.sh ["search text"]
set -u
API=http://127.0.0.1:8018/api/v1
Q="${1:-VPN}"
login() { curl -s -X POST "$API/auth/login" -H 'Accept: application/json' -H 'Content-Type: application/json' \
  -d "{\"email\":\"$1\",\"password\":\"Demo-Pass-2026!\"}" | php -r 'echo json_decode(stream_get_contents(STDIN),true)["token"] ?? "";'; }
SUP=$(login supervisor@example.test)
ID=$(curl -s "$API/tickets?q=$Q" -H "Authorization: Bearer $SUP" -H 'Accept: application/json' | php -r '$j=json_decode(stream_get_contents(STDIN),true); echo $j["data"][0]["id"] ?? "";')
EMP=$(login employee@example.test)
echo "> GET /tickets/$ID as employee@example.test (the ticket belongs to student@example.test)"
curl -s -i "$API/tickets/$ID" -H "Authorization: Bearer $EMP" -H 'Accept: application/json' | grep -E '^HTTP|^X-Correlation-Id|^\{'
echo
for T in "$SUP" "$EMP"; do curl -s -o /dev/null -X POST "$API/auth/logout" -H "Authorization: Bearer $T" -H 'Accept: application/json'; done
