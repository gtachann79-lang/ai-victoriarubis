#!/usr/bin/env bash
# Tests for agent-watchdog.sh memory guard: warns the owner once when free RAM
# stays low for a while, stays quiet on short spikes, re-arms after recovery.
#
# Run:  bash scripts/test_agent_watchdog_memory.sh
set -uo pipefail
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TMP=$(mktemp -d); trap 'rm -rf "$TMP"' EXIT
export WATCHDOG_LOG="$TMP/log" MEMINFO="$TMP/meminfo"
export WATCHDOG_MEM_WARN_PCT=10 WATCHDOG_MEM_WARN_TICKS=3
# shellcheck source=/dev/null
source "$DIR/agent-watchdog.sh"

SENT=0
notify_owner() { SENT=$((SENT + 1)); LAST_MSG="$2"; return 0; }
mem() { printf 'MemTotal: %s kB\nMemAvailable: %s kB\n' "$1" "$2" >"$MEMINFO"; }

fail=0
expect() { [ "$SENT" -eq "$1" ] || { echo "FAIL: $2 (sent=$SENT, want $1)"; fail=1; }; }

mem 4000000 2000000; check_memory; check_memory; check_memory
expect 0 "plenty of memory must not notify"

mem 4000000 200000; check_memory; check_memory
expect 0 "short spike (2 ticks < 3) must not notify"
mem 4000000 2000000; check_memory
mem 4000000 200000; check_memory; check_memory
expect 0 "low streak must reset after recovery"
check_memory
expect 1 "3 low ticks in a row must notify"
echo "$LAST_MSG" | grep -q "памят" || { echo "FAIL: message must mention memory: $LAST_MSG"; fail=1; }

check_memory; check_memory; check_memory
expect 1 "must notify only once per low period"

mem 4000000 2000000; check_memory
mem 4000000 200000; check_memory; check_memory; check_memory
expect 2 "must notify again after recovery and a new low period"

[ "$fail" -eq 0 ] && echo "OK: memory guard" || exit 1
