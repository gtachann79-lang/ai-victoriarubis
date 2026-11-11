#!/usr/bin/env bash
# Daily 21:00 Perm: ask the tech agent (room "agent") to send Tatyana the funnel report.
set -u
ROOM=agent
LOG=/root/ai-victoriarubis/logs/alarm_funnel.log
TASK="Будильник 21:00: пришли Татьяне через reply (chat_id 414469685) сводку по воронке строго по /root/ai-victoriarubis/core/funnel_report.md"
if ! tmux has-session -t "$ROOM" 2>/dev/null; then
  echo "$(date '+%F %T') room $ROOM not found, NOT sent" >>"$LOG"; exit 1
fi
tmux send-keys -t "$ROOM" -l "$TASK" && sleep 0.5 && tmux send-keys -t "$ROOM" Enter
echo "$(date '+%F %T') sent to $ROOM" >>"$LOG"
