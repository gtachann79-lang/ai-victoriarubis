#!/usr/bin/env bash
# Tests for agent-watchdog.sh memory guard: when free RAM stays low it first
# cleans up by itself (browser restart), warns the owner only if still low
# after that, stays quiet on short spikes, re-arms only after real recovery.
#
# Run:  bash scripts/test_agent_watchdog_memory.sh
set -uo pipefail
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TMP=$(mktemp -d); trap 'rm -rf "$TMP"' EXIT
export WATCHDOG_LOG="$TMP/log" MEMINFO="$TMP/meminfo"
export WATCHDOG_MEM_WARN_PCT=10 WATCHDOG_MEM_WARN_TICKS=3
# shellcheck source=/dev/null
source "$DIR/agent-watchdog.sh"

SENT=0; CLEANED=0
notify_owner() { SENT=$((SENT + 1)); LAST_MSG="$2"; return 0; }
mem_cleanup() { CLEANED=$((CLEANED + 1)); }
mem() { printf 'MemTotal: %s kB\nMemAvailable: %s kB\n' "$1" "$2" >"$MEMINFO"; }

fail=0
expect() { [ "$SENT" -eq "$1" ] || { echo "FAIL: $2 (sent=$SENT, want $1)"; fail=1; }; }

mem 4000000 2000000; check_memory; check_memory; check_memory
expect 0 "plenty of memory must not notify"

mem 4000000 200000; check_memory; check_memory
expect 0 "short spike (2 ticks < 3) must not notify"
mem 4000000 2000000; check_memory
mem 4000000 200000; check_memory; check_memory
[ "$CLEANED" -eq 0 ] || { echo "FAIL: low streak must reset after recovery"; fail=1; }
check_memory
[ "$CLEANED" -eq 1 ] || { echo "FAIL: 3 low ticks must start cleanup (cleaned=$CLEANED)"; fail=1; }
expect 0 "first low period must clean up, not notify"

check_memory; check_memory; check_memory
expect 1 "still low after cleanup must notify"
echo "$LAST_MSG" | grep -q "памят" || { echo "FAIL: message must mention memory: $LAST_MSG"; fail=1; }
[ "$CLEANED" -eq 1 ] || { echo "FAIL: cleanup must run once per low period"; fail=1; }

check_memory; check_memory; check_memory
expect 1 "must notify only once per low period"

# Hovering just above the threshold (12%) must not re-arm: no alert spam.
mem 4000000 480000; check_memory
mem 4000000 200000; check_memory; check_memory; check_memory; check_memory; check_memory; check_memory
expect 1 "small bounce above threshold must not re-arm the alert"

mem 4000000 2000000; check_memory
mem 4000000 200000; check_memory; check_memory; check_memory
[ "$CLEANED" -eq 2 ] || { echo "FAIL: real recovery must re-arm cleanup (cleaned=$CLEANED)"; fail=1; }
check_memory; check_memory; check_memory
expect 2 "must notify again after recovery and a new low period"

[ "$fail" -eq 0 ] && echo "OK: memory guard" || exit 1
