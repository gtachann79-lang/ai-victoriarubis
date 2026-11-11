#!/usr/bin/env bash
# Daily 09:00 Perm alarm: give the marketer (Olya) her morning task.
# Run by olya-morning-alarm.timer; can be run by hand for a test.
set -u
ROOM=agent-marketing
LOG=/root/ai-victoriarubis/logs/alarm_marketing.log
TASK="Задача от Татьяны (будильник 9:00): Пришли мне план контента на сегодня с готовыми текстами на утверждение"
if ! tmux has-session -t "$ROOM" 2>/dev/null; then
  echo "$(date '+%F %T') room $ROOM not found, task NOT sent" >>"$LOG"; exit 1
fi
tmux send-keys -t "$ROOM" -l "$TASK" && sleep 0.5 && tmux send-keys -t "$ROOM" Enter
echo "$(date '+%F %T') sent to $ROOM" >>"$LOG"
