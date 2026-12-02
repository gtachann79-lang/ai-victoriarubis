#!/usr/bin/env python3
"""Move old sections of agents' core/handoff.md into core/archive/handoff_YYYY-MM.md.

Keeps the title/intro and the newest "## " sections that fit into BUDGET bytes,
but always keeps everything from the latest summary section ("сброс"/"итог"/"сводка").
Run nightly from cron before the night reset (agents append afterwards).
Usage: handoff_trim.py [--budget N] FILE...
"""
import datetime
import os
import re
import sys

BUDGET = 30_000
MARKER_RE = re.compile(r"сброс|итог|сводка", re.I)
POINTER_TAG = "<!-- handoff-archive -->"
POINTER = (f"{POINTER_TAG} Старые записи перенесены в core/archive/handoff_ГГГГ-ММ.md "
           "(искать: grep -i 'слово' core/archive/*). Здесь — только свежее.\n")


def split(text, budget, marker_re=MARKER_RE):
    """Return (head, old, keep) with head + old + keep == text."""
    parts = re.split(r"(?m)^(?=## )", text)
    head, sections = parts[0], parts[1:]
    if not sections:
        return text, "", ""
    last_marker = max((i for i, s in enumerate(sections) if marker_re.search(s.split("\n", 1)[0])),
                      default=len(sections) - 1)
    start, size = len(sections), 0
    for i in range(len(sections) - 1, -1, -1):
        size += len(sections[i].encode())
        if i < last_marker and size > budget:
            break
        start = i
    return head, "".join(sections[:start]), "".join(sections[start:])


def trim_file(path, budget=BUDGET, month=None):
    text = open(path, encoding="utf-8").read()
    head, old, keep = split(text, budget)
    if not old:
        return 0
    month = month or datetime.date.today().strftime("%Y-%m")
    arch_dir = os.path.join(os.path.dirname(path), "archive")
    os.makedirs(arch_dir, exist_ok=True)
    with open(os.path.join(arch_dir, f"handoff_{month}.md"), "a", encoding="utf-8") as f:
        f.write(old if old.endswith("\n") else old + "\n")
    if POINTER_TAG not in head:
        head = head.rstrip("\n") + "\n\n" + POINTER + "\n"
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(head + keep)
    os.replace(tmp, path)
    return len(old.encode())


def main(argv):
    budget = BUDGET
    if argv[:1] == ["--budget"]:
        budget, argv = int(argv[1]), argv[2:]
    for p in argv:
        if os.path.exists(p):
            moved = trim_file(p, budget)
            print(f"{p}: moved {moved} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
