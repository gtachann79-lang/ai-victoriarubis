#!/usr/bin/env bash
# Runs @reboot. If a tariff upgrade is pending, tell the owner what the server got.
FLAG=/root/ai-victoriarubis/state/vdsina_upgrade_pending
[ -f "$FLAG" ] || exit 0
sleep 90
ram=$(awk '/^MemTotal:/{printf "%.1f", $2/1048576}' /proc/meminfo)
cpu=$(nproc)
if awk -v r="$ram" 'BEGIN{exit !(r>6)}'; then
  text="Олег: сервер перешёл на новый тариф. Память теперь ${ram} ГБ, ядер ${cpu}. Команда перезапущена."
else
  text="Олег: сервер перезагрузился, но память всё ещё ${ram} ГБ. Утром проверю тариф в кабинете хостинга."
fi
python3 -c "import sys; sys.path.insert(0,'/root/ai-victoriarubis/scripts'); from check_balances import tg_send; tg_send(sys.argv[1])" "$text"
echo "$(date '+%F %T') boot report: RAM ${ram} GB, CPU ${cpu}" >>/root/ai-victoriarubis/logs/vdsina_upgrade.log
rm -f "$FLAG"
