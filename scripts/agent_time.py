#!/usr/bin/env python3
"""How long the owner talked to the agents on a given Perm day.

Source: Telegram messages from the owner in ~/.claude/projects/*/*.jsonl
(Hermes/Vanya is not counted). Sessions: pauses <= 15 min stay in one
session; each session gets +3 min for reading/typing the last reply.

Usage: agent_time.py [YYYY-MM-DD]   (default: today in Perm)
"""
import glob
import os
import re
import sys
from datetime import date, datetime, timedelta, timezone

OWNER_ID = "414469685"
PERM = timezone(timedelta(hours=5))
GAP = timedelta(minutes=15)
TAIL_MIN = 3
PROJECTS = os.path.expanduser("~/.claude/projects")

TAG_RE = re.compile(r'user_id=\\?"(\d+)\\?" ts=\\?"([0-9T:.\-]+)Z\\?"')


def collect(root, user_id, day):
    seen = set()
    for path in glob.glob(os.path.join(root, "*", "*.jsonl")):
        try:
            with open(path, encoding="utf-8", errors="ignore") as f:
                for ln in f:
                    if user_id not in ln:
                        continue
                    for uid, ts in TAG_RE.findall(ln):
                        if uid == user_id:
                            seen.add(ts)
        except OSError:
            continue
    out = []
    for ts in seen:
        t = datetime.fromisoformat(ts).replace(tzinfo=timezone.utc)
        if t.astimezone(PERM).date() == day:
            out.append(t)
    return sorted(out)


def session_minutes(ts):
    if not ts:
        return 0
    total = timedelta()
    start = prev = ts[0]
    for t in ts[1:]:
        if t - prev > GAP:
            total += prev - start + timedelta(minutes=TAIL_MIN)
            start = t
        prev = t
    total += prev - start + timedelta(minutes=TAIL_MIN)
    return round(total.total_seconds() / 60)


def fmt(minutes, count):
    h, m = divmod(minutes, 60)
    dur = f"{h} ч {m} мин" if h else f"{m} мин"
    return f"Время с агентами: {dur} (сообщений {count})"


def main():
    day = date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else datetime.now(PERM).date()
    ts = collect(PROJECTS, OWNER_ID, day)
    print(fmt(session_minutes(ts), len(ts)))


if __name__ == "__main__":
    main()
