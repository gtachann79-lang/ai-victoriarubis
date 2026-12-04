#!/usr/bin/env bash
# Saturday run: find viral competitor reels, hand the file to Olya, warn Oleg when HikerAPI credit runs low.
set -uo pipefail
cd /root/ai-victoriarubis/scripts/viral_reels
out=$(python3 viral_reels.py $(grep -v '^\s*#' /root/ai-victoriarubis/state/competitors.txt) 2>&1)
echo "[$(date '+%F %T')] $out"
file=$(echo "$out" | grep -o '/root/ai-marketing/materials/viral_reels_[0-9-]*\.md' | head -1)
found=$(echo "$out" | grep -o 'found=[0-9]*' | cut -d= -f2)
if [ -n "$file" ]; then
  tmux send-keys -t agent-marketing "Задача от тех-спеца (еженедельно, урок 14): новые залетевшие рилсы конкурентов — ${found:-0} шт., файл $file. Перепиши идеи под Татьяну (со ссылкой на оригинал), добавь в reels_adapted.md и учти в плане рилсов на следующую неделю (план — к понедельнику)."
  sleep 1; tmux send-keys -t agent-marketing Enter
fi
key=$(cut -d= -f2 /root/ai-victoriarubis/secrets/hikerapi.env)
left=$(curl -s -A curl/8 -H "x-access-key: $key" https://api.hikerapi.com/sys/balance | python3 -c "import json,sys;print(json.load(sys.stdin).get('requests',0))" 2>/dev/null || echo "?")
echo "hikerapi requests left: $left"
if [ "$left" != "?" ] && [ "$left" -lt 30 ]; then
  tmux send-keys -t agent "СЛУЖЕБНОЕ: HikerAPI — бесплатных запросов осталось $left (хватит на 1–2 недели). Предупреди Татьяну и спроси, пополнять ли."
  sleep 1; tmux send-keys -t agent Enter
fi
