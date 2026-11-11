#!/usr/bin/env bash
# Every Friday 18:00 Perm: weekly content review task for the marketer (Olya).
set -u
ROOM=agent-marketing
LOG=/root/ai-victoriarubis/logs/alarm_weekly_review.log
TASK="Задача от Татьяны (будильник, пятница 18:00): Пришли разбор недели и предложения на следующую неделю. Правила — /root/ai-marketing/core/weekly_review.md"
if ! tmux has-session -t "$ROOM" 2>/dev/null; then
  echo "$(date '+%F %T') room $ROOM not found, NOT sent" >>"$LOG"; exit 1
fi
tmux send-keys -t "$ROOM" -l "$TASK" && sleep 0.5 && tmux send-keys -t "$ROOM" Enter
echo "$(date '+%F %T') sent to $ROOM" >>"$LOG"
