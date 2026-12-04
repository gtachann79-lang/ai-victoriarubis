#!/usr/bin/env python3
"""Tests for weekend_summary.py: Monday digest of who wrote the secretary on the weekend."""
import json, os, tempfile, importlib.util
spec = importlib.util.spec_from_file_location("ws", os.path.join(os.path.dirname(os.path.abspath(__file__)), "weekend_summary.py"))
ws = importlib.util.module_from_spec(spec); spec.loader.exec_module(ws)

SAT = 1794596400  # 2026-11-14 00:00 Perm
MON = 1794769200  # 2026-11-16 00:00 Perm
d = tempfile.mkdtemp(); os.makedirs(os.path.join(d, "history"))
def put(cid, entries): json.dump(entries, open(os.path.join(d, "history", f"{cid}.json"), "w"), ensure_ascii=False)
put(1, [{"who": "client", "text": "Хочу пробную неделю", "ts": SAT + 3600, "name": "Аня (@anya)"}])
put(2, [{"who": "client", "text": "старое", "ts": SAT - 3600, "name": "Петя"}])
put(3, [{"who": "client", "text": "Вопрос про ПАРУ", "ts": MON - 60, "name": "Оля"},
        {"who": "me", "text": "ответила", "ts": MON - 30}])
put(4, [{"who": "client", "text": "Без имени", "ts": SAT + 10}])

assert ws.weekend_bounds(MON + 9 * 3600) == (SAT, MON)
text = ws.build_summary(d, MON + 9 * 3600)
assert "Аня (@anya)" in text and "Хочу пробную неделю" in text, text
assert "Петя" not in text, text
assert "Оля" in text and "уже ответила" in text, text
assert "Без имени" in text, text
assert text.startswith("За выходные секретарю написали 3"), text

empty = tempfile.mkdtemp(); os.makedirs(os.path.join(empty, "history"))
assert ws.build_summary(empty, MON + 9 * 3600) == "За выходные секретарю никто не писал."
print("PASS")
