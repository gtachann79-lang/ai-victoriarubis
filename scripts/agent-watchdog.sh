#!/usr/bin/env bash
# agent-watchdog.sh — держит агента живым: перезапускает при падении,
# чистит зависшие копии-дубликаты, замечает исчерпание лимита Claude
# и пишет владельцу напрямую, когда агент сам ответить не может.
set -uo pipefail
export HOME="${HOME:-/root}"
# ~/.local/bin — туда Claude Code ставит себя при самообновлении, ~/.bun/bin —
# движок моста. Без этих двух папок в путях перезапущенный агент падает с
# ошибкой "claude: No such file or directory".
export PATH="$HOME/.local/bin:$HOME/.bun/bin:$PATH"
# Сторож — системная служба (root, не пользовательская сессия), а команды
# `systemctl --user` (для Hermes-агентов) без этого не видят службы вообще:
# молча решают, что агент упал, хотя он жив. Нужно, даже если Hermes-агентов
# пока нет.
export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/0}"

LOG="${WATCHDOG_LOG:-$HOME/watchdog.log}"
INTERVAL="${WATCHDOG_INTERVAL:-5}"
COOLDOWN="${WATCHDOG_COOLDOWN:-30}"
GRACE="${WATCHDOG_GRACE:-60}"

declare -A AGENTS=(
  [agent]="/root/ai-victoriarubis"
  [agent-marketing]="/root/ai-marketing"
  [agent-assistant]="/root/ai-assistant"
  [agent-sales]="/root/ai-sales"
  [agent-Eduard]="/root/ai-eduard"
  [agent-strategist]="/root/ai-strategist"
  [agent-nastya]="/root/ai-nastya"
  [agent-montage]="/root/ai-montage"
)

declare -A HERMES=(
  [hermes-gateway]="/root/.hermes"
)
declare -A HERMES_WHO=(
  [hermes-gateway]="Ваня (тех-спец на Hermes)"
)

declare -A LAST_RESTART=()
declare -A LIMIT_NOTIFIED=()
declare -A HERMES_DOWN=()
declare -A HERMES_NOTIFIED=()
declare -A HERMES_RESTARTED=()
DOWN_AFTER="${WATCHDOG_HERMES_DOWN_AFTER:-3}"
DISK_WARN_PCT="${WATCHDOG_DISK_WARN_PCT:-20}"
DISK_NOTIFIED=""
MEMINFO="${MEMINFO:-/proc/meminfo}"
MEM_WARN_PCT="${WATCHDOG_MEM_WARN_PCT:-10}"
# Ticks of INTERVAL seconds: 24 x 5s = 2 minutes of low memory before warning,
# so short spikes (one render, one browser page) do not spam the owner.
MEM_WARN_TICKS="${WATCHDOG_MEM_WARN_TICKS:-24}"
MEM_LOW_TICKS=0
MEM_NOTIFIED=""

log() { echo "$(date '+%F %T') $*" >>"$LOG" 2>/dev/null || true; }

confirm_startup() {
  local name="$1" i scr
  for i in $(seq 1 40); do
    sleep 2
    tmux has-session -t "$name" 2>/dev/null || return 0
    scr=$(tmux capture-pane -t "$name" -p 2>/dev/null)
    if echo "$scr" | grep -q "bypass permissions on"; then
      log "startup complete for $name"; return 0
    elif echo "$scr" | grep -q "Bypass Permissions mode"; then
      tmux send-keys -t "$name" Down; sleep 0.5; tmux send-keys -t "$name" Enter
      log "accepted bypass-permissions dialog for $name"
    elif echo "$scr" | grep -q "for local development"; then
      tmux send-keys -t "$name" Enter
      log "confirmed dev-channels dialog for $name"
    fi
  done
}

ensure() {
  local name="$1" dir="$2" now last
  tmux has-session -t "$name" 2>/dev/null && return 0

  now=$(date +%s)
  last=${LAST_RESTART[$name]:-0}
  if (( now - last < COOLDOWN )); then
    return 0
  fi
  LAST_RESTART[$name]=$now

  if [ -x "$dir/start.sh" ]; then
    tmux new-session -d -s "$name" -c "$dir" "./start.sh"
    confirm_startup "$name" &
    log "restarted $name (dir $dir)"
  else
    log "ERROR $name: no executable start.sh in $dir"
  fi
}

pulse() {
  local name="$1" now last pane_pid
  tmux has-session -t "$name" 2>/dev/null || return 0
  now=$(date +%s); last=${LAST_RESTART[$name]:-0}
  (( now - last < GRACE )) && return 0
  pane_pid=$(tmux list-panes -t "$name" -F '#{pane_pid}' 2>/dev/null | head -1)
  [ -n "$pane_pid" ] || return 0
  if ! pgrep -P "$pane_pid" -f "server.ts" >/dev/null 2>&1 \
     && ! ps -o args= -p "$pane_pid" 2>/dev/null | grep -q "dangerously-load-development-channels"; then
    log "NO PULSE for $name (Telegram bridge dead) — restarting"
    LAST_RESTART[$name]=$now
    tmux kill-session -t "$name" 2>/dev/null
  fi
}

sweep() {
  local name="$1" dir="$2" live_pid pid pcwd
  live_pid=$(tmux list-panes -t "$name" -F '#{pane_pid}' 2>/dev/null | head -1)
  [ -n "$live_pid" ] || return 0
  for pid in $(pgrep -f 'server:dashi-channel' 2>/dev/null); do
    [ "$pid" = "$live_pid" ] && continue
    pcwd=$(readlink "/proc/$pid/cwd" 2>/dev/null) || continue
    case "$pcwd" in
      "$dir"|"$dir"/*) kill "$pid" 2>/dev/null && log "swept orphan claude $pid for $name (cwd $pcwd)" ;;
    esac
  done
}

notify_owner() {
  local src="$1" msg="$2" env_file token uid
  if [ -f "$src" ]; then env_file="$src"; else env_file="$src/secrets/channel.env"; fi
  token=$(grep -m1 '^TELEGRAM_BOT_TOKEN=' "$env_file" 2>/dev/null | cut -d= -f2-)
  uid=$(grep -m1 -E '^TELEGRAM_ALLOWED_USER_IDS=|^TELEGRAM_ALLOWED_USERS=' "$env_file" 2>/dev/null | cut -d= -f2- | cut -d, -f1)
  if [ -z "$token" ] || [ -z "$uid" ]; then
    log "notify_owner: missing token/user id in $env_file"
    return 1
  fi
  curl -s -m 10 "https://api.telegram.org/bot${token}/sendMessage" \
    --data-urlencode "chat_id=${uid}" --data-urlencode "text=${msg}" >/dev/null
}

check_hermes() {
  local unit="$1" dir="$2" who="$3" state
  state=$(systemctl --user is-active "$unit" 2>/dev/null)

  if [ "$state" = "active" ]; then
    HERMES_DOWN[$unit]=0
    HERMES_NOTIFIED[$unit]=""
    HERMES_RESTARTED[$unit]=""
    return 0
  fi

  HERMES_DOWN[$unit]=$(( ${HERMES_DOWN[$unit]:-0} + 1 ))
  [ "${HERMES_DOWN[$unit]}" -ge "$DOWN_AFTER" ] || return 0

  if [ -z "${HERMES_RESTARTED[$unit]:-}" ]; then
    HERMES_RESTARTED[$unit]=1
    systemctl --user reset-failed "$unit" 2>/dev/null
    systemctl --user restart "$unit" 2>/dev/null
    log "hermes unit $unit is ${state:-unknown} — tried to revive it"
  fi

  [ -n "${HERMES_NOTIFIED[$unit]:-}" ] && return 0
  notify_owner "$dir/.env" "${who}: я не работаю и не отвечаю в чате. Пробую подняться сама. Если через пару минут молчу — скажи тех-спецу." \
    && HERMES_NOTIFIED[$unit]=1
  log "hermes unit $unit is ${state:-unknown} — notified owner"
}

check_disk() {
  local used_pct free_pct total used avail msg
  read -r used avail total < <(df / --output=used,avail,size --block-size=1G | tail -1)
  used_pct=$(( used * 100 / total ))
  free_pct=$(( 100 - used_pct ))
  if [ "$free_pct" -le "$DISK_WARN_PCT" ]; then
    [ -n "$DISK_NOTIFIED" ] && return 0
    msg="Внимание: на сервере мало места — занято ${used_pct}% (свободно ${avail} ГБ из ${total} ГБ). Пора увеличить объём."
    notify_owner "/root/ai-victoriarubis" "$msg" && DISK_NOTIFIED=1
    log "disk ${used_pct}% used (${avail}GB free / ${total}GB total) — notified owner"
  else
    DISK_NOTIFIED=""
  fi
}

check_memory() {
  local total avail free_pct msg
  read -r total avail < <(awk '/^MemTotal:/{t=$2} /^MemAvailable:/{a=$2} END{print t, a}' "$MEMINFO")
  [ -n "${total:-}" ] && [ "$total" -gt 0 ] || return 0
  free_pct=$(( avail * 100 / total ))
  if [ "$free_pct" -gt "$MEM_WARN_PCT" ]; then
    MEM_LOW_TICKS=0; MEM_NOTIFIED=""; return 0
  fi
  MEM_LOW_TICKS=$(( MEM_LOW_TICKS + 1 ))
  [ "$MEM_LOW_TICKS" -ge "$MEM_WARN_TICKS" ] || return 0
  [ -n "$MEM_NOTIFIED" ] && return 0
  msg="Внимание: на сервере кончается оперативная память — свободно ${free_pct}% ($(( avail / 1024 )) МБ из $(( total / 1024 )) МБ). Агенты могут перезапуститься и забыть текущие задачи. Пора увеличить память сервера."
  notify_owner "/root/ai-victoriarubis" "$msg" && MEM_NOTIFIED=1
  log "memory low: ${free_pct}% free (${avail}kB of ${total}kB) — notified owner"
}

check_limit() {
  local name="$1" dir="$2" pane reset_time msg menu=""
  tmux has-session -t "$name" 2>/dev/null || return 0
  pane=$(tmux capture-pane -t "$name" -p 2>/dev/null)

  if echo "$pane" | grep -qiF 'Stop and wait for limit to reset' \
     && echo "$pane" | grep -qiF 'Upgrade your plan' \
     && echo "$pane" | grep -qiF 'What do you want to do?'; then
    menu=1
    tmux send-keys -t "$name" Enter 2>/dev/null
    log "limit prompt answered for $name (chose: stop and wait for reset)"
  fi

  if echo "$pane" | grep -vE '\||grep' | grep -qiE 'usage limit reached|limit reached.*resets?'; then
    [ -n "${LIMIT_NOTIFIED[$name]:-}" ] && return 0
    reset_time=$(echo "$pane" | grep -oiE 'resets?[^0-9]{0,8}[0-9]{1,2}(:[0-9]{2})?\s*(am|pm)?' | tail -1 \
      | grep -oiE '[0-9]{1,2}(:[0-9]{2})?\s*(am|pm)?')
    if [ -n "$reset_time" ]; then
      msg="${name} сейчас недоступен — кончился лимит Claude, освободится примерно в ${reset_time}."
    else
      msg="${name} сейчас недоступен — кончился лимит Claude. Точное время на экране не разобрал."
    fi
    notify_owner "$dir" "$msg" && LIMIT_NOTIFIED[$name]=1
    log "usage-limit hit for $name (reset: ${reset_time:-unknown}), notified owner"
  elif [ -n "${LIMIT_NOTIFIED[$name]:-}" ] && [ -z "$menu" ]; then
    LIMIT_NOTIFIED[$name]=""
    tmux send-keys -t "$name" Enter 2>/dev/null
    log "usage-limit cleared for $name, nudged"
  fi
}

main() {
  log "watchdog started (pid $$)"
  # Watchdog (re)start = every agent session is (re)created: after a reboot or
  # a crash of the service. Anything sent in the last minutes may be lost.
  notify_owner "/root/ai-victoriarubis" "Команда агентов только что перезапустилась ($(date '+%H:%M') по серверу). Если ты писала кому-то в последние минуты и ответа нет — отправь сообщение ещё раз." \
    || log "startup notice failed"
  while true; do
    for name in "${!AGENTS[@]}"; do
      ensure "$name" "${AGENTS[$name]}"
      sweep  "$name" "${AGENTS[$name]}"
      pulse  "$name"
      check_limit "$name" "${AGENTS[$name]}"
    done
    for unit in "${!HERMES[@]}"; do
      check_hermes "$unit" "${HERMES[$unit]}" "${HERMES_WHO[$unit]}"
    done
    check_disk
    check_memory
    sleep "$INTERVAL"
  done
}

if [[ "${BASH_SOURCE[0]}" == "${0}" ]]; then
  main
fi
