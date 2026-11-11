#!/usr/bin/env bash
# Night job 2026-11-12 03:00 Perm: upgrade VDSINA tariff to 8 GB, then make sure
# the team restarts on the new memory. Falls back to a plain team restart.
set -u
DIR=/root/ai-victoriarubis/scripts
LOG=/root/ai-victoriarubis/logs/vdsina_upgrade.log
mem_gb() { awk '/^MemTotal:/{printf "%.1f", $2/1048576}' /proc/meminfo; }

echo "$(date '+%F %T') night job start, RAM $(mem_gb) GB" >>"$LOG"
if ! python3 "$DIR/vdsina_upgrade.py" >>"$LOG" 2>&1; then
  echo "$(date '+%F %T') upgrade failed -> plain team restart" >>"$LOG"
  systemctl restart agent-watchdog.service
  exit 1
fi
# Provider usually reboots the VM itself. Give it 4 minutes.
sleep 240
echo "$(date '+%F %T') still up after upgrade, RAM $(mem_gb) GB -> reboot to apply" >>"$LOG"
sync
systemctl reboot
