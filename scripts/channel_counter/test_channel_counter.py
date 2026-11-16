import unittest
from channel_counter import classify, db, save, stats, report, wants_report

DAY = 86400
NOW = 1_800_000_000


def upd(uid, old, new, ts, bot=False, link=None):
    cm = {"chat": {"id": -100}, "date": ts,
          "old_chat_member": {"status": old, "user": {"id": uid}},
          "new_chat_member": {"status": new, "user": {"id": uid, "first_name": "A", "is_bot": bot}}}
    if link:
        cm["invite_link"] = {"name": link, "invite_link": "https://t.me/+x"}
    return {"update_id": 1, "chat_member": cm}


class T(unittest.TestCase):
    def setUp(self):
        self.c = db(":memory:")

    def add(self, *a, **k):
        ev = classify(upd(*a, **k))
        if ev:
            save(self.c, ev)
        return ev

    def test_classify(self):
        self.assertEqual(classify(upd(1, "left", "member", NOW))["kind"], "join")
        self.assertEqual(classify(upd(1, "member", "kicked", NOW))["kind"], "leave")
        self.assertIsNone(classify(upd(1, "member", "administrator", NOW)))
        self.assertIsNone(classify({"update_id": 1, "message": {}}))

    def test_stats(self):
        self.add(1, "left", "member", NOW - 2 * DAY, link="threads")
        self.add(2, "left", "member", NOW - 3600, bot=True)
        self.add(2, "member", "left", NOW - 600)            # left within a day
        self.add(3, "left", "member", NOW - 20 * DAY)
        self.add(3, "member", "left", NOW - 19 * DAY)
        self.add(3, "left", "member", NOW - 100)             # repeat join
        s1, s7 = stats(self.c, NOW, 1), stats(self.c, NOW, 7)
        self.assertEqual((s1["joins"], s1["leaves"], s1["net"]), (2, 1, 1))
        self.assertEqual((s1["short"], s1["bots"], s1["repeat"]), (1, 1, 1))
        self.assertEqual(s7["by_link"], {"threads": 1, "без ссылки": 2})
        self.assertIn("30 дней: пришли 4, ушли 2", report(self.c, NOW))


class Cmd(unittest.TestCase):
    def m(self, text, uid=7, typ="private"):
        return {"chat": {"type": typ}, "from": {"id": uid}, "text": text}

    def test_wants_report(self):
        self.assertTrue(wants_report(self.m("/stats"), 7))
        self.assertTrue(wants_report(self.m("/start"), 7))
        self.assertFalse(wants_report(self.m("/start", uid=8), 7))
        self.assertFalse(wants_report(self.m("/stats", typ="group"), 7))


if __name__ == "__main__":
    unittest.main()
