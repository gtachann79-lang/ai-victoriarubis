#!/usr/bin/env python3
"""Monday digest for Tatyana: who wrote the Telegram secretary over the weekend.

Run by cron on Monday morning; prints the digest, or sends it with --send.
"""
import datetime, glob, json, os, subprocess, sys, time

TZ = datetime.timezone(datetime.timedelta(hours=5))  # Perm
STATE = "/root/business-secretary/state"
REMIND = "/root/ai-victoriarubis/scripts/remind_owner.sh"


def weekend_bounds(now_ts):
    """(Saturday 00:00, Monday 00:00) of the weekend that just ended, Perm time."""
    now = datetime.datetime.fromtimestamp(now_ts, TZ)
    monday = (now - datetime.timedelta(days=now.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
    return int((monday - datetime.timedelta(days=2)).timestamp()), int(monday.timestamp())


def build_summary(state_dir, now_ts):
    start, end = weekend_bounds(now_ts)
    lines = []
    for path in sorted(glob.glob(os.path.join(state_dir, "history", "*.json"))):
        try:
            hist = json.load(open(path))
        except (OSError, ValueError):
            continue
        weekend = [h for h in hist if h.get("who") == "client" and start <= h.get("ts", 0) < end]
        if not weekend:
            continue
        last = weekend[-1]
        name = next((h["name"] for h in reversed(hist) if h.get("name")), "без имени")
        answered = any(h.get("who") == "me" and h.get("ts", 0) > last["ts"] for h in hist)
        status = " (ты уже ответила)" if answered else ""
        lines.append(f"• {name}: «{last['text'][:120]}»{status}")
    if not lines:
        return "За выходные секретарю никто не писал."
    return f"За выходные секретарю написали {len(lines)} чел.:\n" + "\n".join(lines) + \
        "\n\nСекретарь всем ответил и пообещал, что ты напишешь в понедельник."


if __name__ == "__main__":
    text = build_summary(STATE, time.time())
    if "--send" in sys.argv:
        subprocess.run([REMIND, text], check=True)
    else:
        print(text)
