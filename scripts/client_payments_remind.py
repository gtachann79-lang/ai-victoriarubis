#!/usr/bin/env python3
"""Daily: remind Tatyana about clients' monthly support payments.

Reads the table in /root/ai-shared-brain/CLIENT_PAYMENTS.md:
| Клиент | Тариф | Сопровождение ₽/мес | Следующая оплата (YYYY-MM-DD) | Статус | Ссылка |
3 days before the date and on the date itself (if status is not «оплачено») -> Telegram via remind_owner.sh.
Also after the date while still unpaid (once a day, up to 7 days).
"""
import datetime, re, subprocess, sys

TABLE = "/root/ai-shared-brain/CLIENT_PAYMENTS.md"
REMIND = "/root/ai-victoriarubis/scripts/remind_owner.sh"


def rows(text):
    for line in text.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) >= 5 and re.fullmatch(r"\d{4}-\d{2}-\d{2}", cells[3]):
            yield {"client": cells[0], "price": cells[2].split()[0], "due": datetime.date.fromisoformat(cells[3]),
                   "status": cells[4].lower(), "link": cells[5] if len(cells) > 5 else ""}


def messages(text, today):
    out = []
    for r in rows(text):
        if "оплачено" in r["status"]:
            continue
        days = (r["due"] - today).days
        when = r["due"].strftime("%d.%m")
        link = f"\nСсылка на оплату (перешли клиенту): {r['link']}" if r["link"] else ""
        if days == 3:
            out.append(f"Через 3 дня, {when}, оплата сопровождения: {r['client']}, {r['price']} ₽.{link}")
        elif days == 0:
            out.append(f"Сегодня оплата сопровождения: {r['client']}, {r['price']} ₽. Когда оплатит — скажи Олегу.{link}")
        elif -7 <= days < 0:
            out.append(f"Оплата сопровождения просрочена на {-days} дн.: {r['client']}, {r['price']} ₽ (срок был {when}).{link}")
    return out


def main():
    for msg in messages(open(TABLE).read(), datetime.date.today()):
        subprocess.run([REMIND, msg], check=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())
