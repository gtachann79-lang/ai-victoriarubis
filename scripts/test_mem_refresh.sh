#!/usr/bin/env bash
# Dry-run test: script must run, report every agent/browser, change nothing.
set -uo pipefail
out=$(DRY_RUN=1 HANDOFF_WAIT=0 MCP_LIMIT_MB=1 BROWSER_LIMIT_MB=1 \
  bash /root/ai-victoriarubis/scripts/mem_refresh.sh 2>&1)
rc=$?
fail=0
[ $rc -eq 0 ] || { echo "FAIL: exit $rc"; fail=1; }
echo "$out" | grep -q "agent-marketing: playwright-mcp" || { echo "FAIL: no agent-marketing line"; fail=1; }
echo "$out" | grep -q "vk-browser: [0-9]*MB" || { echo "FAIL: no vk-browser line"; fail=1; }
echo "$out" | grep -q "DRY: systemctl restart" || { echo "FAIL: low limits must trigger restart (dry)"; fail=1; }
# Oleg (agent) is cleaned at night too: his playwright-mcp leaked to 1.3GB in 15 days (03.12).
echo "$out" | grep -q "\] agent: playwright-mcp" || { echo "FAIL: no agent (Oleg) line"; fail=1; }
echo "$out" | grep -qE "DRY: systemctl restart agent$" || { echo "FAIL: Oleg not restarted at night"; fail=1; }
# Day mode: enough RAM -> does nothing.
d1=$(DRY_RUN=1 DAY_MODE=1 LOW_RAM_MB=1 bash /root/ai-victoriarubis/scripts/mem_refresh.sh 2>&1)
echo "$d1" | grep -q "nothing to do" || { echo "FAIL: day mode with enough RAM must do nothing"; fail=1; }
echo "$d1" | grep -q "DRY: systemctl" && { echo "FAIL: day mode restarted with enough RAM"; fail=1; }
# Day mode: low RAM -> never touches agents (only browsers, or skips if someone busy).
d2=$(DRY_RUN=1 DAY_MODE=1 LOW_RAM_MB=999999 BROWSER_LIMIT_MB=1 bash /root/ai-victoriarubis/scripts/mem_refresh.sh 2>&1)
echo "$d2" | grep -qE "DRY: (tmux send-keys|systemctl restart agent(-(marketing|nastya|assistant|sales|strategist|montage))?$)" && { echo "FAIL: day mode touched an agent"; fail=1; }
echo "$d2" | grep -qE "is busy|DRY: systemctl restart (vk|agent)-browser" || { echo "FAIL: day mode low RAM: no browser restart and no busy skip"; fail=1; }
[ $fail -eq 0 ] && echo "PASS" || { echo "$out"; exit 1; }
