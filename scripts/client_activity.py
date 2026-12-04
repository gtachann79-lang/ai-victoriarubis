#!/usr/bin/env python3
"""Daily quiet check: do clients actually use their helpers? (Tatyana 26.11.2026)

Reads only timestamps of the client's own messages from the helper's Hermes
state.db -- never the text (client privacy). If a client has been silent for
SILENT_DAYS, tells Tatyana once per silence episode and asks Oleg's room for a
soft nudge text. No AI calls here; the only limit spent is Oleg writing the text.
"""
import datetime as dt
import json
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

SILENT_DAYS = 2
STATE = Path("/root/ai-victoriarubis/state/client_activity.json")
REMIND = "/root/ai-victoriarubis/scripts/remind_owner.sh"

# who = client, helper = helper's name, until = last day to watch (trial end or
# end of support); drop or extend when the client's status changes.
CLIENTS = [
    {"who": "Катя", "helper": "Мария", "db": "/home/katya/.hermes/state.db", "until": "2026-12-01"},
    {"who": "Алевтина", "helper": "Геннадий", "db": "/home/alevtina/.hermes/state.db", "until": "2026-11-27"},
]


def last_user_ts(db):
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        row = con.execute("select max(timestamp) from messages where role='user'").fetchone()
    finally:
        con.close()
    return row[0] if row and row[0] else None


def check(clients, state_path, now, notify):
    state = json.loads(state_path.read_text()) if state_path.exists() else {}
    today = dt.date.fromtimestamp(now).isoformat()
    for c in clients:
        if c.get("until") and today > c["until"]:
            continue
        if not Path(c["db"]).exists():
            continue
        last = last_user_ts(c["db"])
        if last is None:
            continue
        days = int((now - last) // 86400)
        if days < SILENT_DAYS or state.get(c["who"]) == last:
            continue
        since = dt.datetime.fromtimestamp(last).strftime("%d.%m")
        notify(f"{c['who']} не пишет своему помощнику ({c['helper']}) уже {days} дн., "
               f"последний раз — {since}. Олег сейчас подготовит мягкий текст, чтобы ей помочь.")
        state[c["who"]] = last
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state_path.write_text(json.dumps(state, ensure_ascii=False))


def send(text):
    subprocess.run([REMIND, text], check=False)
    ask = (f"СЛУЖЕБНОЕ (активность клиентов): {text} Подготовь Татьяне через reply мягкий текст "
           "для клиента: общие подсказки, без упоминания, что именно клиент писал помощнику.")
    subprocess.run(["tmux", "send-keys", "-t", "agent", "-l", ask], check=False)
    time.sleep(0.5)
    subprocess.run(["tmux", "send-keys", "-t", "agent", "Enter"], check=False)


if __name__ == "__main__":
    dry = "--dry" in sys.argv
    check(CLIENTS, Path("/tmp/client_activity_dry.json") if dry else STATE, time.time(),
          notify=print if dry else send)
