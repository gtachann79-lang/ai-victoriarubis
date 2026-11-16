import unittest
from viral_reels import pick_viral, older_than_cutoff

NOW = 1_800_000_000
DAY = 86400


def item(code, views, comments, age_days):
    return {"media": {"code": code, "play_count": views, "comment_count": comments,
                      "taken_at": NOW - age_days * DAY, "caption": {"text": "t " + code}}}


class T(unittest.TestCase):
    def test_pick(self):
        items = [item("a", 150_000, 10, 5), item("b", 5_000, 900, 5),
                 item("c", 5_000, 10, 5), item("d", 500_000, 10, 90)]
        got = pick_viral(items, NOW, days=60, min_views=100_000, min_comments=500, seen=set())
        self.assertEqual([r["code"] for r in got], ["a", "b"])
        self.assertEqual(got[0]["url"], "https://www.instagram.com/reel/a/")

    def test_seen_skipped(self):
        got = pick_viral([item("a", 150_000, 0, 1)], NOW, 60, 100_000, 500, seen={"a"})
        self.assertEqual(got, [])

    def test_cutoff(self):
        self.assertTrue(older_than_cutoff([item("x", 0, 0, 61)], NOW, 60))
        self.assertFalse(older_than_cutoff([item("x", 0, 0, 10)], NOW, 60))
        self.assertTrue(older_than_cutoff([], NOW, 60))


if __name__ == "__main__":
    unittest.main()
