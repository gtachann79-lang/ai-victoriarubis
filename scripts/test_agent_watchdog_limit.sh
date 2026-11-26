#!/bin/bash
# Limit alarm must survive a flicker: notify only after LIMIT_TICKS ticks on screen.
S="$(dirname "$0")/agent-watchdog.sh"
declare -A LIMIT_NOTIFIED=() LIMIT_SEEN=()
LIMIT_TICKS=6
eval "$(sed -n '/^check_limit()/,/^}/p' "$S")"

PANE=""; NOTES=0; NUDGE=0
tmux() { case "$1" in has-session) return 0;; capture-pane) echo "$PANE";; send-keys) NUDGE=$((NUDGE+1));; esac; }
notify_owner() { NOTES=$((NOTES+1)); }
log() { :; }
fail=0
chk() { [ "$1" = "$2" ] || { echo "FAIL $3: got $1 want $2"; fail=1; }; }

# Flicker: 2 ticks, then gone -> no alarm, no nudge.
PANE="5-hour limit reached ∙ resets 7pm"; check_limit a d; check_limit a d
PANE="ok"; check_limit a d
chk "$NOTES" 0 flicker; chk "$NUDGE" 0 flicker-nudge

# Own pane showing this test's source (quotes, `=`) -> never an alarm.
PANE='      16 +PANE="5-hour limit reached ∙ resets 7pm"'
for _ in 1 2 3 4 5 6 7 8; do check_limit a d; done
chk "$NOTES" 0 self-display

# Real limit: stays 8 ticks -> exactly one alarm.
PANE="5-hour limit reached ∙ resets 7pm"
for _ in 1 2 3 4 5 6 7 8; do check_limit a d; done
chk "$NOTES" 1 real

# Limit gone -> one nudge.
PANE="ok"; check_limit a d; check_limit a d
chk "$NUDGE" 1 cleared

[ "$fail" = 0 ] && echo ALL_OK || exit 1
