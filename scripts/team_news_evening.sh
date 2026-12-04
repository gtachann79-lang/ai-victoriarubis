#!/usr/bin/env bash
# Daily 21:30 Perm: ask each team agent to add 2-5 lines of today's news to the shared board.
set -u
LOG=/root/ai-victoriarubis/logs/team_news.log
MSG="СЛУЖЕБНОЕ (новости дня): допиши в /root/ai-shared-brain/NEWS.md 2–5 строк о важном за сегодня для остальных агентов (решения, изменения, договорённости, даты). Формат [ГГГГ-ММ-ДД] [твоё имя] текст. Если важного не было — ничего не пиши. Татьяне не пиши."
for room in agent agent-marketing agent-assistant agent-sales agent-strategist agent-montage; do
  if tmux has-session -t "$room" 2>/dev/null; then
    tmux send-keys -t "$room" -l "$MSG" && sleep 0.5 && tmux send-keys -t "$room" Enter
    echo "$(date '+%F %T') sent to $room" >>"$LOG"
  else
    echo "$(date '+%F %T') room $room not found" >>"$LOG"
  fi
done
