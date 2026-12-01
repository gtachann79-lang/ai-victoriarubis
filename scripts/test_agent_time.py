import os
import sys
import tempfile
import unittest
from datetime import date, datetime, timezone

sys.path.insert(0, os.path.dirname(__file__))
import agent_time as at


def line(ts, uid="414469685", mid="1"):
    # jsonl stores the channel tag JSON-escaped
    return ('{"message":{"content":"<channel source=\\"telegram\\" chat_id=\\"%s\\" '
            'user_id=\\"%s\\" ts=\\"%s\\" message_id=\\"%s\\">hi</channel>"}}\n' % (uid, uid, ts, mid))


def utc(s):
    return datetime.fromisoformat(s).replace(tzinfo=timezone.utc)


class SessionsTest(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(at.session_minutes([]), 0)

    def test_single_message_counts_tail(self):
        self.assertEqual(at.session_minutes([utc("2026-12-01T05:00:00")]), 3)

    def test_gap_splits_sessions(self):
        ts = [utc("2026-12-01T05:00:00"), utc("2026-12-01T05:10:00"),  # 10 + 3
              utc("2026-12-01T06:00:00")]                               # new session: 3
        self.assertEqual(at.session_minutes(ts), 16)

    def test_gap_exactly_15_same_session(self):
        ts = [utc("2026-12-01T05:00:00"), utc("2026-12-01T05:15:00")]
        self.assertEqual(at.session_minutes(ts), 18)


class CollectTest(unittest.TestCase):
    def test_filters_user_day_and_dedupes(self):
        with tempfile.TemporaryDirectory() as d:
            sub = os.path.join(d, "-root-ai-x")
            os.makedirs(sub)
            with open(os.path.join(sub, "a.jsonl"), "w") as f:
                f.write(line("2026-12-01T05:00:00.000Z"))
                f.write(line("2026-12-01T05:00:00.000Z"))            # duplicate
                f.write(line("2026-12-01T05:05:00.000Z", uid="999"))  # other user
                f.write(line("2026-11-30T18:30:00.000Z"))            # 30.11 23:30 Perm
                f.write(line("2026-11-30T19:30:00.000Z"))            # 01.12 00:30 Perm
            with open(os.path.join(sub, "b.jsonl"), "w") as f:
                f.write(line("2026-12-01T05:02:00.000Z", mid="2"))
            ts = at.collect(d, "414469685", date(2026, 12, 1))
            self.assertEqual(len(ts), 3)
            self.assertEqual(ts[0], utc("2026-11-30T19:30:00"))


class FormatTest(unittest.TestCase):
    def test_format(self):
        self.assertEqual(at.fmt(345, 128), "Время с агентами: 5 ч 45 мин (сообщений 128)")
        self.assertEqual(at.fmt(40, 5), "Время с агентами: 40 мин (сообщений 5)")
        self.assertEqual(at.fmt(0, 0), "Время с агентами: 0 мин (сообщений 0)")


if __name__ == "__main__":
    unittest.main()
