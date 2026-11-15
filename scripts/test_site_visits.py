import unittest
from site_visits import visits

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


if __name__ == "__main__":
    unittest.main()
