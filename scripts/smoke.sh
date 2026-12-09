#!/usr/bin/env bash
# Smoke test the live API (no spend): config, board, commands, tools, scene.
set -u
PORT="${1:-8787}"
BASE="http://127.0.0.1:$PORT"
fail=0
check() {
  local name="$1" path="$2"
  local code
  code=$(curl -s -o /dev/null -w '%{http_code}' "$BASE$path")
  if [ "$code" = "200" ]; then echo "  ok  $name ($code)"; else echo "  FAIL $name ($code) $path"; fail=$((fail+1)); fi
}
echo "smoke $BASE"
check config /api/config
check board /api/board
check commands /api/commands
check tools /api/tools
check scene /api/scene
check boards /api/boards
check index /
if [ "$fail" -gt 0 ]; then echo "smoke: $fail failures"; exit 1; fi
echo "smoke: all ok"
