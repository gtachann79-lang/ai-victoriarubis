#!/usr/bin/env bash
# mem_refresh.sh — nightly RAM cleanup.
# playwright-mcp (an agent's browser "hands") leaks memory over days.
# If an agent's playwright-mcp children exceed MCP_LIMIT_MB, ask the agent to
# save core/handoff.md, wait, then restart its systemd service.
# Browsers (agent-browser, vk-browser) are restarted when over BROWSER_LIMIT_MB.
# Oleg (agent) is included last: his /clear does not restart MCP, so it leaked too.
set -uo pipefail

MCP_LIMIT_MB="${MCP_LIMIT_MB:-600}"
BROWSER_LIMIT_MB="${BROWSER_LIMIT_MB:-1200}"
HANDOFF_WAIT="${HANDOFF_WAIT:-180}"
DRY_RUN="${DRY_RUN:-0}"
# DAY_MODE=1 (daytime cron): browsers only, only when RAM is low and no agent is busy.
DAY_MODE="${DAY_MODE:-0}"
LOW_RAM_MB="${LOW_RAM_MB:-1500}"
AGENTS="${AGENTS:-agent-marketing agent-nastya agent-assistant agent-sales agent-strategist agent-montage agent}"
BROWSERS="${BROWSERS:-agent-browser vk-browser}"

log() { echo "[$(date '+%F %T')] $*"; }
run() { if [ "$DRY_RUN" = 1 ]; then log "DRY: $*"; else "$@"; fi; }

# Sum RSS (MB) of all descendants of $1 whose cmdline matches $2.
descendants_rss_mb() {
  local root="$1" pattern="$2"
  ps -eo pid=,ppid=,rss=,args= | awk -v root="$root" -v pat="$pattern" '
    { pid=$1; ppid[pid]=$2; rss[pid]=$3; $1=$2=$3=""; cmd[pid]=$0 }
    END {
      total=0
      for (p in ppid) {
        if (cmd[p] !~ pat) continue
        q=p; hops=0
        while (q != "" && q != root && q > 1 && hops < 50) { q=ppid[q]; hops++ }
        if (q == root) total += rss[p]
      }
      printf "%d\n", total/1024
    }'
}

# Sum RSS (MB) of chrome processes using profile dir $1.
profile_rss_mb() {
  ps -eo rss=,args= | awk -v prof="$1/profile" 'index($0, prof) && /chrome/ {t+=$1} END {printf "%d\n", t/1024}'
}

avail_mb() { free -m | awk '/^Mem:/{print $7}'; }
agents_busy() {
  local s
  for s in $AGENTS agent-Eduard; do
    tmux capture-pane -pt "$s" 2>/dev/null | grep -q "esc to interrupt" && { echo "$s"; return 0; }
  done
  return 1
}

if [ "$DAY_MODE" = 1 ]; then
  a=$(avail_mb)
  if [ "$a" -ge "$LOW_RAM_MB" ]; then
    log "day: RAM available ${a}MB >= ${LOW_RAM_MB}MB, nothing to do"
    exit 0
  fi
  if busy=$(agents_busy); then
    log "day: RAM available ${a}MB low, but $busy is busy — skip browser restart"
    exit 0
  fi
  AGENTS=""
fi

restarted=()
for svc in $AGENTS; do
  pane_pid=$(tmux list-panes -t "$svc" -F '#{pane_pid}' 2>/dev/null | head -1)
  [ -n "$pane_pid" ] || continue
  mb=$(descendants_rss_mb "$pane_pid" "playwright-mcp")
  log "$svc: playwright-mcp ${mb}MB"
  [ "$mb" -gt "$MCP_LIMIT_MB" ] || continue
  run tmux send-keys -t "$svc" "СЛУЖЕБНОЕ от тех-спеца: через 3 минуты ночной перезапуск (чистка памяти). Запиши в core/handoff.md кратко: последние разговоры, обещания, что в работе. Никому не пиши." Enter
  run sleep 2
  run tmux send-keys -t "$svc" Enter
  restarted+=("$svc")
done

if [ "${#restarted[@]}" -gt 0 ]; then
  run sleep "$HANDOFF_WAIT"
  for svc in "${restarted[@]}"; do
    log "restart $svc"
    run systemctl restart "$svc"
  done
  run sleep 40
  for svc in "${restarted[@]}"; do
    run tmux send-keys -t "$svc" "СЛУЖЕБНОЕ: тебя перезапустили для чистки памяти сервера. Прочитай core/handoff.md и продолжай работу по нему. Никому не пиши об этом."
    run sleep 1
    run tmux send-keys -t "$svc" Enter
  done
fi

for b in $BROWSERS; do
  mb=$(profile_rss_mb "/root/$b")
  log "$b: ${mb}MB"
  if [ "$mb" -gt "$BROWSER_LIMIT_MB" ]; then
    log "restart $b"
    run systemctl restart "$b"
  fi
done

log "done; RAM available $(free -m | awk '/^Mem:/{print $7}')MB"
