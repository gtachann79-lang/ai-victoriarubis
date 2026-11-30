import unittest
import json, os, tempfile
from site_visits import visits, per_day, merge, load_history, save_history

IPHONE = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X)"


def line(ip, ua, path="/photo_hero.webp", day="15/Nov/2026"):
    return f'{ip} - - [{day}:10:00:00 +0100] "GET {path} HTTP/2.0" 200 1234 "https://gorbunova-ai.ru/" "{ua}"'


class T(unittest.TestCase):
    def test_counts_unique_ip_per_day(self):
        ls = [line("1.1.1.1", IPHONE), line("1.1.1.1", IPHONE), line("2.2.2.2", IPHONE),
              line("1.1.1.1", IPHONE, day="14/Nov/2026")]
        self.assertEqual(len(visits(ls, set())), 3)

    def test_skips_bots_own_and_html_only(self):
        ls = [line("3.3.3.3", "Googlebot/2.1"), line("3.3.3.3", "Mozilla/5.0 (compatible; YandexImages)"),
              line("4.4.4.4", "Mozilla/5.0 (X11; Linux x86_64)"), line("127.0.0.1", IPHONE),
              line("5.5.5.5", IPHONE, path="/")]
        self.assertEqual(visits(ls, {"127.0.0.1"}), set())

    def test_per_day_iso_keys(self):
        v = {("15/Nov/2026", "1.1.1.1"), ("15/Nov/2026", "2.2.2.2"), ("01/Dec/2026", "1.1.1.1")}
        self.assertEqual(per_day(v), {"2026-11-15": 2, "2026-12-01": 1})

    def test_merge_keeps_days_gone_from_logs(self):
        hist = {"2026-11-14": 35, "2026-11-16": 8}
        self.assertEqual(merge(hist, {"2026-11-16": 8, "2026-11-30": 3}),
                         {"2026-11-14": 35, "2026-11-16": 8, "2026-11-30": 3})

    def test_merge_never_lowers_a_day(self):
        self.assertEqual(merge({"2026-11-16": 8}, {"2026-11-16": 5}), {"2026-11-16": 8})
        self.assertEqual(merge({"2026-11-30": 1}, {"2026-11-30": 4}), {"2026-11-30": 4})

    def test_history_roundtrip_and_missing_file(self):
        d = tempfile.mkdtemp()
        p = os.path.join(d, "h.json")
        self.assertEqual(load_history(p), {})
        save_history(p, {"2026-11-16": 8})
        self.assertEqual(load_history(p), {"2026-11-16": 8})


if __name__ == "__main__":
    unittest.main()
