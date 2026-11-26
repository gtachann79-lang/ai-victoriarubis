"""Tests for client_activity.py: daily quiet check of client helpers (no AI)."""
import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import client_activity as ca  # noqa: E402

DAY = 86400
NOW = 1_800_000_000


def make_db(path, user_ts):
    con = sqlite3.connect(path)
    con.execute("create table messages (role text, content text, timestamp real)")
    for ts in user_ts:
        con.execute("insert into messages values ('user', 'secret text', ?)", (ts,))
    con.execute("insert into messages values ('assistant', 'x', ?)", (NOW,))
    con.commit()
    con.close()


class ClientActivityTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.state = self.tmp / "state.json"
        self.sent = []
        self.client = {"who": "Катя", "helper": "Мария", "db": str(self.tmp / "k.db")}

    def run_check(self):
        return ca.check([self.client], self.state, NOW, notify=self.sent.append)

    def test_silent_two_days_alerts_once(self):
        make_db(self.client["db"], [NOW - 3 * DAY])
        self.run_check()
        self.run_check()
        self.assertEqual(len(self.sent), 1)
        self.assertIn("Катя", self.sent[0])
        self.assertIn("Мария", self.sent[0])
        self.assertIn("3 дн", self.sent[0])

    def test_active_client_no_alert(self):
        make_db(self.client["db"], [NOW - 3 * DAY, NOW - 5 * 3600])
        self.run_check()
        self.assertEqual(self.sent, [])

    def test_new_silence_after_activity_alerts_again(self):
        make_db(self.client["db"], [NOW - 3 * DAY])
        self.run_check()
        con = sqlite3.connect(self.client["db"])
        con.execute("insert into messages values ('user', 'y', ?)", (NOW - 2.5 * DAY + DAY,))
        con.commit()
        con.close()
        ca.check([self.client], self.state, NOW + 2 * DAY, notify=self.sent.append)
        self.assertEqual(len(self.sent), 2)

    def test_message_text_never_leaks(self):
        make_db(self.client["db"], [NOW - 3 * DAY])
        self.run_check()
        self.assertNotIn("secret", self.sent[0])
        self.assertNotIn("secret", self.state.read_text())

    def test_missing_db_is_skipped(self):
        self.run_check()
        self.assertEqual(self.sent, [])

    def test_until_date_passed_client_skipped(self):
        make_db(self.client["db"], [NOW - 3 * DAY])
        self.client["until"] = "2020-01-01"
        self.run_check()
        self.assertEqual(self.sent, [])


if __name__ == "__main__":
    unittest.main()
