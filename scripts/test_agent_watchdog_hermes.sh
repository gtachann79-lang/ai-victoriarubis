#!/usr/bin/env bash
# Tests for agent-watchdog.sh check_hermes: revives a crashed Hermes unit,
# but leaves alone a unit that was turned off on purpose (disabled) or is in
# the middle of a graceful stop (deactivating). Down-streak must reset per key.
#
# Run:  bash scripts/test_agent_watchdog_hermes.sh
set -uo pipefail
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TMP=$(mktemp -d); trap 'rm -rf "$TMP"' EXIT
export WATCHDOG_LOG="$TMP/log" WATCHDOG_HERMES_DOWN_AFTER=3
# shellcheck source=/dev/null
source "$DIR/agent-watchdog.sh"

STATE=active ENABLED=enabled RESTARTS=0 SENT=0
systemctl() {
  case "$*" in
    *is-active*) echo "$STATE" ;;
    *is-enabled*) echo "$ENABLED" ;;
    *" restart "*) RESTARTS=$((RESTARTS + 1)) ;;
  esac
  return 0
}
notify_owner() { SENT=$((SENT + 1)); return 0; }

fail=0
expect() { [ "$RESTARTS" -eq "$1" ] && [ "$SENT" -eq "$2" ] \
  || { echo "FAIL: $3 (restarts=$RESTARTS sent=$SENT, want $1/$2)"; fail=1; }; }
tick() { for _ in $(seq "$1"); do check_hermes "alevtina:hermes-gateway" "/x" "Геннадий"; done; }

STATE=failed ENABLED=disabled; tick 5
expect 0 0 "disabled (turned off on purpose) unit must not be revived"

STATE=deactivating ENABLED=enabled; tick 5
expect 0 0 "graceful stop in progress must not be revived"

# Streak must reset on recovery for client keys (user:unit), not accumulate.
STATE=failed; tick 2; STATE=active; tick 1; STATE=failed; tick 2
expect 0 0 "down streak must reset after recovery for user:unit keys"

tick 1
expect 1 1 "3 down ticks in a row must revive and notify"

[ "$fail" -eq 0 ] && echo "OK: hermes guard" || exit 1
