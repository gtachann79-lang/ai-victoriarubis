#!/usr/bin/env bash
# Daily: refresh the kie-models skill and the kie.ai model catalog.
# If models were added/removed, ask the tech agent (room "agent") to update core/kie_cheatsheet.md.
# Tatyana is not notified (lesson 11, step 6).
set -u
cd /root/ai-victoriarubis
LOG=logs/kie_catalog.log; NEW=state/kie_models.new.json; OLD=state/kie_models.json
(cd /tmp && timeout 180 npx -y skills add https://kie.ai --skill kie-models -g --agent claude-code -y >/dev/null 2>&1) || echo "$(date '+%F %T') skill update failed" >>"$LOG"
KEY=$(grep -E '^KIE_API_KEY=' secrets/kie.env | cut -d= -f2-)
curl -s --max-time 60 -H "Authorization: Bearer $KEY" https://api.kie.ai/api/v1/models >"$NEW"
if [ "$(jq -r '.code' "$NEW" 2>/dev/null)" != "200" ]; then echo "$(date '+%F %T') catalog fetch failed" >>"$LOG"; rm -f "$NEW"; exit 1; fi
DIFF=$(diff <(jq -r '.data.models[].model' "$OLD" 2>/dev/null | sort) <(jq -r '.data.models[].model' "$NEW" | sort) | grep '^[<>]' | sed 's/^</убрали:/; s/^>/новая:/' | tr '\n' ' ')
mv "$NEW" "$OLD"
if [ -n "$DIFF" ]; then
  echo "$(date '+%F %T') changes: $DIFF" >>"$LOG"
  MSG="СЛУЖЕБНОЕ (kie.ai): в каталоге изменения: $DIFF. Если затрагивает шпаргалку — поправь core/kie_cheatsheet.md (каталог state/kie_models.json). Татьяне не пиши."
  tmux has-session -t agent 2>/dev/null && tmux send-keys -t agent -l "$MSG" && sleep 0.5 && tmux send-keys -t agent Enter
else
  echo "$(date '+%F %T') no changes" >>"$LOG"
fi
