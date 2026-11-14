#!/usr/bin/env python3
"""Warn Tatyana in Telegram when the weekly Claude subscription limit runs low.

Agreed 2026-11-12: below 20% left -> tell her, she decides on the Max plan.
Alerts once per level (80/90/95% used) per weekly cycle. Run hourly (systemd timer).
"""
import json, os, sys, urllib.parse, urllib.request
from datetime import datetime

CREDS = '/root/.claude/.credentials.json'
ENV = '/root/ai-victoriarubis/secrets/channel.env'
STATE = '/root/ai-victoriarubis/state/claude_usage_alert.json'
LEVELS = (80, 90, 95)


def fetch_usage():
    token = json.load(open(CREDS))['claudeAiOauth']['accessToken']
    req = urllib.request.Request('https://api.anthropic.com/api/oauth/usage', headers={
        'Authorization': 'Bearer ' + token, 'anthropic-beta': 'oauth-2025-04-20'})
    return json.load(urllib.request.urlopen(req, timeout=30))


def cycle_key(resets_at):
    """Stable id of a limit window: resets_at drifts by sub-seconds between API calls,
    so round it to the nearest 10 minutes."""
    if not resets_at:
        return None
    t = datetime.fromisoformat(resets_at).timestamp()
    return int(round(t / 600) * 600)


def decide(usage, state_path):
    """Return alert text if a new level was crossed this cycle, else None."""
    week = usage['seven_day']
    used, resets = float(week['utilization']), week['resets_at']
    try:
        state = json.load(open(state_path))
    except (OSError, ValueError):
        state = {}
    if state.get('cycle') != cycle_key(resets):
        state = {'cycle': cycle_key(resets), 'alerted': 0}
    level = max((l for l in LEVELS if used >= l), default=0)
    if level < state['alerted'] and used < LEVELS[0]:
        # usage dropped below all levels within the same window: manual "full reset"
        state['alerted'] = 0
        with open(state_path, 'w') as f:
            json.dump(state, f)
    if level <= state['alerted']:
        return None
    state['alerted'] = level
    with open(state_path, 'w') as f:
        json.dump(state, f)
    day = datetime.fromisoformat(resets).strftime('%d.%m')
    left = 100 - round(used)
    return (f'Татьяна, лимит подписки Claude на неделю почти кончился: осталось {left}%. '
            f'Обновится {day}. Сначала используйте «Полный сброс» (claude.ai → Настройки → Использование, действует до 11.12), '
            f'если его уже нет — решаем про тариф Max, иначе агенты могут замолчать.')


def decide_5h(usage, state_path, level=85):
    """Alert once per 5-hour window when the short limit is nearly used up."""
    w = usage.get('five_hour') or {}
    used, resets = float(w.get('utilization') or 0), w.get('resets_at')
    try:
        state = json.load(open(state_path))
    except (OSError, ValueError):
        state = {}
    if used < level or state.get('alerted_5h') == cycle_key(resets):
        return None
    state['alerted_5h'] = cycle_key(resets)
    with open(state_path, 'w') as f:
        json.dump(state, f)
    t = datetime.fromisoformat(resets).astimezone().strftime('%H:%M')
    return (f'Татьяна, короткий лимит Claude (на 5 часов) почти кончился: потрачено {round(used)}%. '
            f'Обновится в {t} по серверу. Если агенты нужны прямо сейчас — нажми «Сброс Fable» '
            f'(claude.ai → Настройки → Использование), он обнуляет именно этот 5-часовой лимит.')


def send(text):
    env = dict(l.strip().split('=', 1) for l in open(ENV) if '=' in l and not l.startswith('#'))
    chat = env['TELEGRAM_ALLOWED_USER_IDS'].split(',')[0].strip()
    data = urllib.parse.urlencode({'chat_id': chat, 'text': text}).encode()
    urllib.request.urlopen(f"https://api.telegram.org/bot{env['TELEGRAM_BOT_TOKEN']}/sendMessage",
                           data=data, timeout=30)


def main():
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    usage = fetch_usage()
    print(f"{datetime.now():%Y-%m-%d %H:%M} weekly used {usage['seven_day']['utilization']}%")
    for msg in (decide(usage, STATE), decide_5h(usage, STATE + '.5h')):
        if msg:
            send(msg)
            print('alert sent')


if __name__ == '__main__':
    sys.exit(main())
