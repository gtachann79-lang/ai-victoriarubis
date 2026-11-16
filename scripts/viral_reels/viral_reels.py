#!/usr/bin/env python3
"""Find viral reels of competitors via HikerAPI (course lesson 14).

Usage: viral_reels.py [--days 60] [--min-views 100000] [--min-comments 500] acc1 acc2 ...
Writes /root/ai-marketing/materials/viral_reels_<date>.md and remembers sent reels
in state/viral_reels_seen.json so the same reel is never handed to Olya twice.
Key: secrets/hikerapi.env (HIKERAPI_KEY). Each API call = 1 paid request: keep pages low.
"""
import argparse, datetime, json, os, sys, time, urllib.parse, urllib.request

ROOT = "/root/ai-victoriarubis"
KEY_FILE = f"{ROOT}/secrets/hikerapi.env"
SEEN = f"{ROOT}/state/viral_reels_seen.json"
PKS = f"{ROOT}/state/hikerapi_user_pks.json"
OUT_DIR = "/root/ai-marketing/materials"
API = "https://api.hikerapi.com"
MAX_PAGES = 4  # per account, ~12 reels per page


def _media(it):
    return it.get("media", it)


def older_than_cutoff(items, now, days):
    """True if the page reached reels older than the window (stop paging)."""
    if not items:
        return True
    return min(_media(i).get("taken_at", 0) for i in items) < now - days * 86400


def pick_viral(items, now, days, min_views, min_comments, seen):
    out = []
    for it in items:
        m = _media(it)
        code = m.get("code")
        if not code or code in seen or m.get("taken_at", 0) < now - days * 86400:
            continue
        views = m.get("play_count") or m.get("ig_play_count") or 0
        comments = m.get("comment_count") or 0
        if views >= min_views or comments >= min_comments:
            cap = (m.get("caption") or {}).get("text") or ""
            out.append({"code": code, "url": f"https://www.instagram.com/reel/{code}/", "views": views,
                        "comments": comments, "likes": m.get("like_count") or 0,
                        "date": datetime.date.fromtimestamp(m.get("taken_at", 0)).isoformat(),
                        "caption": cap[:300].replace("\n", " ")})
    return out


def get(path, key, **params):
    url = f"{API}{path}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={"x-access-key": key, "accept": "application/json", "user-agent": "curl/8"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def load(path, default):
    try:
        return json.load(open(path))
    except (OSError, ValueError):
        return default


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("accounts", nargs="+")
    ap.add_argument("--days", type=int, default=60)
    ap.add_argument("--min-views", type=int, default=100_000)
    ap.add_argument("--min-comments", type=int, default=500)
    a = ap.parse_args()
    key = open(KEY_FILE).read().split("=", 1)[1].strip()
    seen, pks = set(load(SEEN, [])), load(PKS, {})
    now, found, calls = int(time.time()), {}, 0
    for acc in (x.lstrip("@") for x in a.accounts):
        try:
            if acc not in pks:
                pks[acc] = str(get("/v1/user/by/username", key, username=acc)["pk"]); calls += 1
            page, reels = None, []
            for _ in range(MAX_PAGES):
                params = {"user_id": pks[acc]}
                if page:
                    params["page_id"] = page
                d = get("/v2/user/clips", key, **params); calls += 1
                items = d.get("response", {}).get("items", [])
                reels += pick_viral(items, now, a.days, a.min_views, a.min_comments, seen)
                page = d.get("next_page_id")
                if not page or older_than_cutoff(items, now, a.days):
                    break
            found[acc] = sorted(reels, key=lambda r: -r["views"])
        except Exception as e:  # one bad account must not stop the rest
            print(f"{acc}: error {e!r}", file=sys.stderr)
            found[acc] = None
    json.dump(pks, open(PKS, "w"))
    total = sum(len(v) for v in found.values() if v)
    lines = [f"# Залетевшие рилсы конкурентов — {datetime.date.today():%d.%m.%Y}",
             f"Окно {a.days} дней; порог: {a.min_views:,} просмотров ИЛИ {a.min_comments} комментариев. Найдено: {total}.", ""]
    for acc, reels in found.items():
        lines.append(f"## @{acc}")
        if reels is None:
            lines.append("- ошибка доступа к аккаунту")
        elif not reels:
            lines.append("- нет новых залетевших рилсов")
        for r in reels or []:
            lines.append(f"- {r['date']} · {r['views']:,} просм. · {r['comments']} комм. · {r['url']}\n  «{r['caption']}»")
        lines.append("")
    out = f"{OUT_DIR}/viral_reels_{datetime.date.today():%Y-%m-%d}.md"
    with open(out, "a") as f:  # several runs a day must not erase each other
        f.write(("\n" if os.path.exists(out) and os.path.getsize(out) else "") + "\n".join(lines))
    json.dump(sorted(seen | {r["code"] for v in found.values() if v for r in v}), open(SEEN, "w"))
    print(f"{out}\nfound={total} api_calls={calls}")


if __name__ == "__main__":
    main()
