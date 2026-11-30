#!/usr/bin/env python3
"""Count real visitors of gorbunova-ai.ru from nginx access logs.

A visit = a browser that loaded photo_hero.webp (bots that only fetch HTML don't),
one per IP per day. Excludes bots, link previews, local/own-server requests and
desktop Linux (X11) browsers (our own Playwright checks).

nginx keeps only 14 days of logs, so per-day counts are accumulated in HISTORY
(a day never goes down; days rotated out of the logs stay). Total = sum of days.

Usage: site_visits.py   -> "today N, total N" (server local date)
"""
import datetime, glob, gzip, json, os, re, subprocess, sys

LOGS = "/var/log/nginx/access.log*"
BAD_UA = re.compile(r"bot|crawl|spider|curl|python|headless|preview|wget|compatible|externalhit|whatsapp|X11", re.I)
HISTORY = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "state", "site_visits_daily.json")
LINE = re.compile(r'^(\S+) \S+ \S+ \[(\d{2}/\w{3}/\d{4}):[^\]]*\] "[^"]*photo_hero[^"]*" \d+ \S+ "[^"]*" "([^"]*)"')


def own_ips():
    ips = {"127.0.0.1", "::1"}
    try:
        ips |= set(subprocess.run(["hostname", "-I"], capture_output=True, text=True).stdout.split())
    except OSError:
        pass
    return ips


def visits(lines, skip_ips):
    """-> set of (day 'dd/Mon/yyyy', ip)."""
    out = set()
    for line in lines:
        m = LINE.match(line)
        if not m:
            continue
        ip, day, ua = m.groups()
        if ip in skip_ips or BAD_UA.search(ua):
            continue
        out.add((day, ip))
    return out


def read_logs():
    for path in sorted(glob.glob(LOGS)):
        opener = gzip.open if path.endswith(".gz") else open
        with opener(path, "rt", errors="replace") as f:
            yield from f


def per_day(v):
    """{(day 'dd/Mon/yyyy', ip)} -> {'yyyy-mm-dd': visitors}."""
    out = {}
    for day, _ in v:
        k = datetime.datetime.strptime(day, "%d/%b/%Y").date().isoformat()
        out[k] = out.get(k, 0) + 1
    return out


def merge(history, counts):
    out = dict(history)
    for day, n in counts.items():
        out[day] = max(out.get(day, 0), n)
    return out


def load_history(path):
    try:
        with open(path) as f:
            return json.load(f)
    except FileNotFoundError:
        return {}


def save_history(path, history):
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(dict(sorted(history.items())), f, indent=1)
    os.replace(tmp, path)


def main():
    hist = merge(load_history(HISTORY), per_day(visits(read_logs(), own_ips())))
    save_history(HISTORY, hist)
    today = datetime.date.today().isoformat()
    print(f"today {hist.get(today, 0)}, total {sum(hist.values())}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
