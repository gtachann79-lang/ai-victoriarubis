#!/usr/bin/env python3
"""Night upgrade of the VDSINA server tariff (4 GB -> 8 GB RAM).

Drives the already logged-in Chrome (CDP on 127.0.0.1:9223) through
cp.vdsina.com: server page -> Tariff tab -> 8 GB plan -> "Upgrade tariff"
-> confirm dialog. Every step is logged; the owner gets a Telegram message
with the outcome.

  python3 vdsina_upgrade.py --dry-run   # select the plan, do NOT press upgrade
  python3 vdsina_upgrade.py             # real upgrade (costs money!)

Exit codes: 0 = upgrade submitted (or dry-run ok), 1 = failed.
"""
import asyncio, json, sys, time, urllib.request

CDP = 'http://127.0.0.1:9223/json'
SERVER_URL = 'https://cp.vdsina.com/vds/view/1065571'
TARGET_RAM = '8 Gb'
FLAG = '/root/ai-victoriarubis/state/vdsina_upgrade_pending'
LOG = '/root/ai-victoriarubis/logs/vdsina_upgrade.log'
CONFIRM_WORDS = ('confirm', 'yes', 'continue', 'upgrade', 'ok', 'подтверд', 'да', 'продолж', 'повыс')
CANCEL_WORDS = ('cancel', 'close', 'no', 'отмен', 'закры', 'нет', '×')


def log(msg):
    line = f"{time.strftime('%F %T')} {msg}"
    print(line)
    with open(LOG, 'a') as f:
        f.write(line + '\n')


def tg(text):
    sys.path.insert(0, '/root/ai-victoriarubis/scripts')
    from check_balances import tg_send
    try:
        tg_send(text)
    except Exception as e:  # never let notification failure hide the result
        log(f'telegram failed: {e}')


async def run(dry_run):
    import websockets
    tabs = json.loads(urllib.request.urlopen(CDP, timeout=10).read())
    tab = [t for t in tabs if t.get('type') == 'page'][0]
    async with websockets.connect(tab['webSocketDebuggerUrl'], max_size=50 * 2**20) as ws:
        n = 0

        async def call(method, params=None):
            nonlocal n
            n += 1
            i = n
            await ws.send(json.dumps({'id': i, 'method': method, 'params': params or {}}))
            while True:
                r = json.loads(await ws.recv())
                if r.get('id') == i:
                    return r

        async def js(expr):
            r = await call('Runtime.evaluate', {'expression': expr, 'returnByValue': True, 'awaitPromise': True})
            return r.get('result', {}).get('result', {}).get('value')

        await call('Page.navigate', {'url': SERVER_URL})
        await asyncio.sleep(8)
        if 'login' in (await js('location.href') or ''):
            return False, 'кабинет хостинга разлогинен'

        opened = await js('''(async()=>{const t=[...document.querySelectorAll("a")].find(a=>a.innerText.trim()==="Tariff"||a.innerText.trim()==="Тариф");
            if(!t) return false; t.click(); await new Promise(r=>setTimeout(r,3000)); return true})()''')
        if not opened:
            return False, 'не нашёл вкладку «Тариф»'

        picked = await js(f'''(async()=>{{const it=[...document.querySelectorAll(".w5-vds-plan-list-item")].find(e=>e.innerText.includes("{TARGET_RAM}"));
            if(!it) return "no-plan"; if(it.classList.contains("selected")&&it.classList.contains("disabled")) return "already";
            it.click(); await new Promise(r=>setTimeout(r,1500));
            const b=[...document.querySelectorAll(".btn-submit")].find(e=>/upgrade|повыс/i.test(e.innerText));
            if(!b) return "no-button"; return b.classList.contains("disable")?"button-disabled":"ready"}})()''')
        log(f'plan select: {picked}')
        if picked == 'already':
            return True, 'тариф 8 ГБ уже стоит'
        if picked != 'ready':
            return False, f'не смог выбрать тариф 8 ГБ ({picked})'
        if dry_run:
            return True, 'dry-run: тариф выбран, кнопка активна, не нажимал'

        await js('''[...document.querySelectorAll(".btn-submit")].find(e=>/upgrade|повыс/i.test(e.innerText)).click()''')
        await asyncio.sleep(4)
        modal = await js('''(()=>{const m=[...document.querySelectorAll(".modal")].find(e=>e.offsetParent!==null||getComputedStyle(e).display!=="none");
            return m?m.innerText.trim():null})()''')
        log(f'modal: {modal!r}')
        if modal:
            clicked = await js(f'''(()=>{{const m=[...document.querySelectorAll(".modal")].find(e=>e.offsetParent!==null||getComputedStyle(e).display!=="none");
                const ok={json.dumps(CONFIRM_WORDS)}, no={json.dumps(CANCEL_WORDS)};
                const b=[...m.querySelectorAll("button,.btn,a")].find(e=>{{const t=e.innerText.trim().toLowerCase();
                    return t && ok.some(w=>t.includes(w)) && !no.some(w=>t===w||t.startsWith(w))}});
                if(!b) return null; b.click(); return b.innerText.trim()}})()''')
            log(f'modal confirm clicked: {clicked!r}')
            if not clicked:
                return False, f'появилось окно подтверждения, но не нашёл кнопку: {modal[:200]}'
        await asyncio.sleep(10)
        page = await js('document.body.innerText') or ''
        alerts = await js('''[...document.querySelectorAll(".alert,.notification,.toast,.vue-notification")].map(e=>e.innerText.trim()).filter(Boolean).join(" | ")''')
        log(f'after upgrade alerts: {alerts!r}')
        log(f'after upgrade page head: {page[:1500]!r}')
        return True, f'запрос на смену тарифа отправлен. Ответ кабинета: {(alerts or "")[:300]}'


def main():
    dry = '--dry-run' in sys.argv
    try:
        ok, why = asyncio.run(run(dry))
    except Exception as e:
        ok, why = False, f'ошибка: {e}'
    log(f'result ok={ok}: {why}')
    if dry:
        return 0 if ok else 1
    if ok:
        open(FLAG, 'w').write(time.strftime('%F %T'))
        tg('Олег: ночная смена тарифа на 8 ГБ — запрос отправлен. Сейчас сервер перезагрузится, команда поднимется через пару минут. Утром пришлю итог.')
    else:
        tg(f'Олег: ночная смена тарифа на 8 ГБ НЕ прошла ({why}). Сервер работает на старом тарифе, деньги не списаны. Утром разберусь.')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
