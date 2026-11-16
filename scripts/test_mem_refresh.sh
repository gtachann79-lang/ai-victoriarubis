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
echo "$out" | grep -qE "^\[.*\] restart agent " && { echo "FAIL: Oleg must never restart"; fail=1; }
echo "$out" | grep -q "^\[.*\] DRY: tmux send-keys -t agent " && { echo "FAIL: Oleg touched"; fail=1; }
[ $fail -eq 0 ] && echo "PASS" || { echo "$out"; exit 1; }
