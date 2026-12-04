#!/usr/bin/env python3
"""Manual-tasks remote: at the planned time, Vera's bot sends Tatyana what to do by hand.

Table /root/ai-shared-brain/RUKAMI.md (filled by Olya):
| Дата (YYYY-MM-DD) | Время (Пермь, ЧЧ:ММ) | Площадка | Что сделать | Текст | Файл | Статус |
Текст: the text itself, or an absolute path to a .txt/.md file with it.
Файл: absolute paths to photo/video/files, comma-separated, may be empty.
Статус: «ждёт» -> the script writes «отправлено ДД.ММ ЧЧ:ММ», «ошибка: ...» or «пропущено».

Usage:
  manual_reminders.py          # cron every 5 min: send what is due
  manual_reminders.py --today  # print the «Руками сегодня» block for Vera's morning review
"""
import datetime, fcntl, os, re, sys
from zoneinfo import ZoneInfo

TABLE = "/root/ai-shared-brain/RUKAMI.md"
ENV = "/root/ai-assistant/secrets/channel.env"
PERM = ZoneInfo("Asia/Yekaterinburg")
MAX_LATE = datetime.timedelta(hours=6)  # older than this -> «пропущено», not sent
PHOTO = {".jpg", ".jpeg", ".png", ".webp"}
VIDEO = {".mp4", ".mov", ".m4v"}


def rows(text):
    for line in text.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 7 or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", cells[0]):
            continue
        try:
            when = datetime.datetime.strptime(f"{cells[0]} {cells[1]}", "%Y-%m-%d %H:%M").replace(tzinfo=PERM)
        except ValueError:
            continue
        yield {"line": line, "when": when, "place": cells[2], "what": cells[3], "text": cells[4],
               "files": [f.strip() for f in cells[5].split(",") if f.strip()], "status": cells[6].lower()}


def waiting(r):
    return r["status"].startswith("ждёт") or r["status"].startswith("ждет")


def due(text, now):
    send, skip = [], []
    for r in rows(text):
        if waiting(r) and r["when"] <= now:
            (send if now - r["when"] <= MAX_LATE else skip).append(r)
    return send, skip


def today_block(text, day):
    items = sorted((r for r in rows(text) if r["when"].date() == day), key=lambda r: r["when"])
    if not items:
        return ""
    lines = ["Руками сегодня (напомню от себя в нужное время, с текстом и файлами):"]
    for r in items:
        note = " (уже напомнила)" if r["status"].startswith("отправлено") else ""
        lines.append(f"- {r['when']:%H:%M} {r['place']} — {r['what']}{note}")
    return "\n".join(lines)


def post_text(r):
    t = r["text"]
    if t.startswith("/") and os.path.splitext(t)[1].lower() in {".txt", ".md"}:
        with open(t, encoding="utf-8") as f:
            return f.read().strip()
    return t


def groups(rs):
    """Rows planned for the same minute go out as one notice."""
    out = {}
    for r in rs:
        out.setdefault(r["when"], []).append(r)
    return [out[k] for k in sorted(out)]


def plan(group):
    """Messages for one notice: header with all tasks, each distinct text once, each distinct file once."""
    head = [f"Руками сейчас ({group[0]['when']:%H:%M}):"] + [f"- {r['place']} — {r['what']}" for r in group]
    steps = [("text", "\n".join(head + ["Текст и файлы — ниже."]))]
    texts = {}
    for r in group:
        t = post_text(r)
        if t:
            texts.setdefault(t, []).append(r["place"])
    for t, places in texts.items():
        steps.append(("text", t if len(texts) == 1 and len(group) == 1 else f"Для {', '.join(places)}:\n{t}"))
    seen = []
    for r in group:
        seen += [f for f in r["files"] if f not in seen]
    return steps + [("file", f) for f in seen]


def set_status(text, r, status):
    cells = r["line"].rstrip().rstrip("|").rsplit("|", 1)[0]
    return text.replace(r["line"], f"{cells}| {status} |", 1)


def media_kind(path):
    ext = os.path.splitext(path)[1].lower()
    return "photo" if ext in PHOTO else "video" if ext in VIDEO else "document"


def _env():
    env = {}
    for line in open(ENV, encoding="utf-8"):
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.strip().split("=", 1)
            env[k] = v.strip().strip('"').strip("'")
    return env["TELEGRAM_BOT_TOKEN"], env["TELEGRAM_ALLOWED_USER_IDS"].split(",")[0].strip()


def send_group(group):
    import requests
    token, chat = _env()
    api = f"https://api.telegram.org/bot{token}"

    def call(method, files=None, **data):
        resp = requests.post(f"{api}/{method}", data={"chat_id": chat, **data}, files=files, timeout=120)
        if not resp.json().get("ok"):
            raise RuntimeError(f"{method}: {resp.json().get('description', resp.status_code)}")

    steps = plan(group)
    for kind, value in steps:
        if kind == "file" and not os.path.isfile(value):
            raise RuntimeError(f"нет файла {value}")
    for kind, value in steps:
        if kind == "text":
            call("sendMessage", text=value)
        else:
            media = media_kind(value)
            with open(value, "rb") as fh:
                call(f"send{media.capitalize()}", files={media: fh})


def run(path, now):
    with open(path, "r+", encoding="utf-8") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        text = fh.read()
        send, skip = due(text, now)
        if not send and not skip:
            return
        for r in skip:
            text = set_status(text, r, "пропущено")
        for group in groups(send):
            try:
                send_group(group)
                status = f"отправлено {now:%d.%m %H:%M}"
            except Exception as e:  # keep going with other groups, show the reason in the table
                status = "ошибка: " + str(e).replace("|", "/")[:120]
            for r in group:
                text = set_status(text, r, status)
        fh.seek(0)
        fh.write(text)
        fh.truncate()


def main():
    now = datetime.datetime.now(PERM)
    if not os.path.exists(TABLE):
        return 0
    if "--today" in sys.argv:
        print(today_block(open(TABLE, encoding="utf-8").read(), now.date()))
        return 0
    run(TABLE, now)
    return 0


if __name__ == "__main__":
    sys.exit(main())
