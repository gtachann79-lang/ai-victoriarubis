#!/usr/bin/env python3
"""Count real visitors of gorbunova-ai.ru from nginx access logs.

A visit = a browser that loaded photo_hero.webp (bots that only fetch HTML don't),
one per IP per day. Excludes bots, link previews, local/own-server requests and
desktop Linux (X11) browsers (our own Playwright checks).

Usage: site_visits.py   -> "today N, total N" (server local date)
"""
import datetime, glob, gzip, re, socket, subprocess, sys

LOGS = "/var/log/nginx/access.log*"
BAD_UA = re.compile(r"bot|crawl|spider|curl|python|headless|preview|wget|compatible|externalhit|whatsapp|X11", re.I)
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


def main():
    v = visits(read_logs(), own_ips())
    today = datetime.date.today().strftime("%d/%b/%Y")
    print(f"today {sum(1 for d, _ in v if d == today)}, total {len(v)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
