#!/usr/bin/env python3
"""Subscriber counter bot for Tatyana's Telegram channel (course lesson 16, bonus).

Long-polls Telegram for chat_member updates, stores every join/leave in SQLite.
/stats in a private chat (owner only) -> summary for 1, 7 and 30 days.

Env (secrets/channel_counter.env): COUNTER_BOT_TOKEN, OWNER_ID.
IPv4 only (Telegram connections from this server sometimes hang on IPv6).
"""
import datetime, json, os, socket, sqlite3, sys, time, urllib.parse, urllib.request

ENV = "/root/ai-victoriarubis/secrets/channel_counter.env"
DB = "/root/ai-victoriarubis/state/channel_counter.db"
JOIN, LEAVE = "join", "leave"
MEMBER = {"member", "administrator", "creator", "restricted"}

# --- IPv4 only -----------------------------------------------------------
_orig_getaddrinfo = socket.getaddrinfo
socket.getaddrinfo = lambda host, *a, **k: [r for r in _orig_getaddrinfo(host, *a, **k) if r[0] == socket.AF_INET]


def env(key):
    for line in open(ENV):
        if line.startswith(key + "="):
            return line.split("=", 1)[1].strip()
    raise SystemExit(f"{key} missing in {ENV}")


def db(path=DB):
    c = sqlite3.connect(path)
    c.execute("""create table if not exists events(
        ts integer, user_id integer, name text, username text, is_bot integer,
        kind text, invite text, chat_id integer)""")
    return c


def classify(update):
    """chat_member update -> event dict or None (not a join/leave)."""
    cm = update.get("chat_member")
    if not cm:
        return None
    old, new = cm["old_chat_member"]["status"], cm["new_chat_member"]["status"]
    if old not in MEMBER and new in MEMBER:
        kind = JOIN
    elif old in MEMBER and new not in MEMBER:
        kind = LEAVE
    else:
        return None
    u = cm["new_chat_member"]["user"]
    return {"ts": cm["date"], "user_id": u["id"], "is_bot": int(u.get("is_bot", False)),
            "name": " ".join(x for x in (u.get("first_name"), u.get("last_name")) if x),
            "username": u.get("username") or "", "kind": kind, "chat_id": cm["chat"]["id"],
            "invite": (cm.get("invite_link") or {}).get("name") or (cm.get("invite_link") or {}).get("invite_link") or ""}


def save(c, ev):
    c.execute("insert into events values(:ts,:user_id,:name,:username,:is_bot,:kind,:invite,:chat_id)", ev)
    c.commit()


def stats(c, now, days):
    since = now - days * 86400
    rows = c.execute("select ts,user_id,is_bot,kind,invite from events where ts>=? order by ts", (since,)).fetchall()
    joins = [r for r in rows if r[3] == JOIN]
    leaves = [r for r in rows if r[3] == LEAVE]
    short = 0
    for ts, uid, *_ in leaves:  # left within 24 h of their last join
        j = c.execute("select max(ts) from events where user_id=? and kind=? and ts<=?", (uid, JOIN, ts)).fetchone()[0]
        if j is not None and ts - j < 86400:
            short += 1
    repeat = sum(1 for ts, uid, *_ in joins
                 if c.execute("select count(*) from events where user_id=? and kind=? and ts<?", (uid, JOIN, ts)).fetchone()[0])
    by_link = {}
    for r in joins:
        by_link[r[4] or "без ссылки"] = by_link.get(r[4] or "без ссылки", 0) + 1
    return {"joins": len(joins), "leaves": len(leaves), "net": len(joins) - len(leaves), "short": short,
            "bots": sum(r[2] for r in joins), "repeat": repeat, "by_link": by_link}


def report(c, now=None):
    now = now or int(time.time())
    out = []
    for days, label in ((1, "Сутки"), (7, "Неделя"), (30, "30 дней")):
        s = stats(c, now, days)
        links = ", ".join(f"{k} {v}" for k, v in sorted(s["by_link"].items(), key=lambda x: -x[1])) or "—"
        out.append(f"{label}: пришли {s['joins']}, ушли {s['leaves']}, итог {s['net']:+d}\n"
                   f"  ушли меньше чем за сутки: {s['short']}, боты: {s['bots']}, вернулись повторно: {s['repeat']}\n"
                   f"  откуда пришли: {links}")
    return "Канал — подписки\n\n" + "\n\n".join(out)


def wants_report(msg, owner):
    """Owner's private /stats or /start -> send the report."""
    return (msg.get("chat", {}).get("type") == "private" and msg.get("from", {}).get("id") == owner
            and (msg.get("text") or "").split("@")[0].strip() in ("/stats", "/start"))


def api(token, method, **params):
    url = f"https://api.telegram.org/bot{token}/{method}"
    data = urllib.parse.urlencode({k: json.dumps(v) if isinstance(v, (list, dict)) else v for k, v in params.items()}).encode()
    with urllib.request.urlopen(url, data, timeout=70) as r:
        return json.load(r)


def main():
    token, owner = env("COUNTER_BOT_TOKEN"), int(env("OWNER_ID"))
    os.makedirs(os.path.dirname(DB), exist_ok=True)
    c, offset = db(), 0
    while True:
        try:
            res = api(token, "getUpdates", offset=offset, timeout=50,
                      allowed_updates=["chat_member", "message"])
        except Exception as e:  # network hiccup: wait and retry
            print(f"{datetime.datetime.now():%F %T} getUpdates error {e!r}", flush=True)
            time.sleep(10)
            continue
        for upd in res.get("result", []):
            offset = upd["update_id"] + 1
            ev = classify(upd)
            if ev:
                save(c, ev)
                continue
            if wants_report(upd.get("message") or {}, owner):
                api(token, "sendMessage", chat_id=owner, text=report(c))


if __name__ == "__main__":
    sys.exit(main())
