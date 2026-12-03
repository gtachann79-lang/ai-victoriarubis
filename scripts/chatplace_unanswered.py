#!/usr/bin/env python3
"""Hourly: Instagram direct messages nobody answered (ChatPlace) -> Telegram to Tatyana.

No LLM involved: talks to the ChatPlace MCP server over plain HTTP JSON-RPC with
CHATPLACE_API_KEY (secrets/channel.env). Rules: core/chatplace_unanswered.md.
Each message id is reported once (state/chatplace_unanswered.json).
"""
import json, os, subprocess, sys, time, urllib.request

ENV = "/root/ai-victoriarubis/secrets/channel.env"
STATE = "/root/ai-victoriarubis/state/chatplace_unanswered.json"
REMIND = "/root/ai-victoriarubis/scripts/remind_owner.sh"
MCP = "https://mcp.chatplace.io/mcp"

RECENT_SEC = 3 * 3600
WAIT_SEC = 30 * 60
FUNNEL_BUTTONS = {"созвон 20 минут", "разбор соцсетей", "неделя за 990 ₽", "демо"}


def pending(chats, now, sent):
    """chats: [{"chat": {...}, "messages": [newest first]}] -> unanswered client messages."""
    out = []
    for c in chats:
        if now - c["chat"].get("lastMessageAt", 0) > RECENT_SEC:
            continue
        texts = [m for m in c["messages"] if m.get("messageType") == 1]
        if not texts:
            continue
        last = texts[0]
        text = (last.get("message") or "").strip()
        if last.get("side") != "client" or not text or text.lower() in FUNNEL_BUTTONS:
            continue
        if now - last["createdAt"] < WAIT_SEC or last["id"] in sent:
            continue
        out.append({"id": last["id"], "name": c["chat"].get("clientName"), "text": text,
                    "wait_min": (now - last["createdAt"]) // 60})
    return out


def _wait(minutes):
    h, m = divmod(int(minutes), 60)
    return f"{h} ч {m} мин" if h else f"{m} мин"


def render(items):
    lines = ["В директе Инстаграма ждут ответа:"]
    for p in items:
        t = p["text"] if len(p["text"]) <= 100 else p["text"][:100] + "…"
        lines.append(f"- {p['name'] or 'без имени'} — «{t}» (ждёт {_wait(p['wait_min'])})")
    return "\n".join(lines)


class Mcp:
    def __init__(self, key):
        self.key, self.session, self.n = key, None, 0

    def _post(self, payload):
        h = {"Authorization": f"Bearer {self.key}", "Content-Type": "application/json",
             "Accept": "application/json, text/event-stream", "User-Agent": "curl/7.81.0"}
        if self.session:
            h["mcp-session-id"] = self.session
        req = urllib.request.Request(MCP, json.dumps(payload).encode(), h)
        with urllib.request.urlopen(req, timeout=30) as r:
            self.session = self.session or r.headers.get("mcp-session-id")
            body = r.read().decode()
        if body.startswith("event:") or body.startswith("data:"):  # SSE framing
            body = next(l[5:] for l in body.splitlines() if l.startswith("data:"))
        return json.loads(body) if body.strip() else None

    def start(self):
        self.n += 1
        self._post({"jsonrpc": "2.0", "id": self.n, "method": "initialize",
                    "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                               "clientInfo": {"name": "unanswered-check", "version": "1"}}})
        self._post({"jsonrpc": "2.0", "method": "notifications/initialized"})

    def call(self, tool, **args):
        self.n += 1
        r = self._post({"jsonrpc": "2.0", "id": self.n, "method": "tools/call",
                        "params": {"name": tool, "arguments": args}})
        if "error" in r or r["result"].get("isError"):
            raise RuntimeError(f"{tool}: {json.dumps(r)[:300]}")
        return json.loads(r["result"]["content"][0]["text"])


def api_key():
    for line in open(ENV):
        if line.startswith("CHATPLACE_API_KEY="):
            return line.split("=", 1)[1].strip().strip('"')
    raise SystemExit("CHATPLACE_API_KEY not found")


def main():
    now = int(time.time())
    mcp = Mcp(api_key())
    mcp.start()
    chats = []
    for ch in mcp.call("chats_list", limit=20)["items"]:
        if now - ch.get("lastMessageAt", 0) <= RECENT_SEC:
            chats.append({"chat": ch, "messages": mcp.call("chats_messages", chatId=ch["id"], limit=5)})
    sent = set(json.load(open(STATE))) if os.path.exists(STATE) else set()
    new = pending(chats, now, sent)
    print(time.strftime("%F %T"), f"recent={len(chats)} new={len(new)}")
    if new:
        subprocess.run([REMIND, render(new)], check=True)
        json.dump(sorted(sent | {p["id"] for p in new}), open(STATE, "w"), ensure_ascii=False)
    return 0


FAIL_FLAG = "/root/ai-victoriarubis/state/chatplace_unanswered.failed"
NET_ERRORS = (TimeoutError, OSError)  # urllib.error.URLError is an OSError
RETRY_WAIT = 60


def main_with_retry():
    """ChatPlace sometimes stalls once (03.12 08:00 read timeout); retry once before alarming."""
    try:
        return main()
    except NET_ERRORS:
        time.sleep(RETRY_WAIT)
        return main()


def run():
    """Wake the tech agent once per outage instead of failing silently in cron."""
    try:
        rc = main_with_retry()
    except Exception as e:
        print(time.strftime("%F %T"), "ERROR", repr(e)[:300])
        if not os.path.exists(FAIL_FLAG):
            open(FAIL_FLAG, "w").write(repr(e)[:300])
            subprocess.run(["tmux", "send-keys", "-t", "agent", "-l",
                            "СЛУЖЕБНОЕ: скрипт проверки директа (scripts/chatplace_unanswered.py) упал, "
                            "см. logs/chatplace_unanswered.log — почини. Татьяне не пиши, если починишь сам."], check=False)
            time.sleep(0.5)
            subprocess.run(["tmux", "send-keys", "-t", "agent", "Enter"], check=False)
        return 1
    if os.path.exists(FAIL_FLAG):
        os.remove(FAIL_FLAG)
    return rc


if __name__ == "__main__":
    sys.exit(run())
