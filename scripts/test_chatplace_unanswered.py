import unittest
from chatplace_unanswered import pending, render

NOW = 1_800_000_000
MIN = 60


def msg(i, side, text, ago_min, mtype=1):
    return {"id": i, "side": side, "message": text, "createdAt": NOW - ago_min * MIN, "messageType": mtype}


def chat(name, last_ago_min, messages):
    return {"chat": {"id": "c-" + str(name), "clientName": name, "lastMessageAt": NOW - last_ago_min * MIN},
            "messages": messages}


class Pending(unittest.TestCase):
    def test_client_text_waiting_over_30_min(self):
        c = chat("Аня", 40, [msg("m1", "client", "Сколько стоит помощник?", 40)])
        self.assertEqual([p["id"] for p in pending([c], NOW, set())], ["m1"])

    def test_too_fresh(self):
        c = chat("Аня", 10, [msg("m1", "client", "Привет", 10)])
        self.assertEqual(pending([c], NOW, set()), [])

    def test_chat_older_than_3_hours_ignored(self):
        c = chat("Аня", 200, [msg("m1", "client", "Привет", 200)])
        self.assertEqual(pending([c], NOW, set()), [])

    def test_answered_by_operator(self):
        c = chat("Аня", 35, [msg("m2", "operator", "Здравствуйте!", 35), msg("m1", "client", "Привет", 60)])
        self.assertEqual(pending([c], NOW, set()), [])

    def test_empty_text_and_funnel_buttons_skipped(self):
        cs = [chat("A", 60, [msg("m1", "client", "", 60)]),
              chat("B", 60, [msg("m2", "client", "Неделя за 990 ₽", 60)]),
              chat("C", 60, [msg("m3", "client", "демо", 60)])]
        self.assertEqual(pending(cs, NOW, set()), [])

    def test_log_entries_ignored_last_chat_text_counts(self):
        c = chat("Аня", 50, [msg("l1", "client", "StoppedStatusLabel", 50, mtype=2),
                             msg("m1", "client", "Хочу разбор", 60)])
        self.assertEqual([p["id"] for p in pending([c], NOW, set())], ["m1"])

    def test_already_sent_once(self):
        c = chat("Аня", 40, [msg("m1", "client", "Привет", 40)])
        self.assertEqual(pending([c], NOW, {"m1"}), [])


class Render(unittest.TestCase):
    def test_one_message_list(self):
        items = [{"id": "m1", "name": "Аня", "text": "x" * 150, "wait_min": 45},
                 {"id": "m2", "name": None, "text": "Привет", "wait_min": 130}]
        out = render(items)
        self.assertTrue(out.startswith("В директе Инстаграма ждут ответа:"))
        self.assertIn("Аня — «" + "x" * 100 + "…» (ждёт 45 мин)", out)
        self.assertIn("без имени — «Привет» (ждёт 2 ч 10 мин)", out)


class Retry(unittest.TestCase):
    def setUp(self):
        import chatplace_unanswered as c
        self.c = c
        self.orig = (c.main, c.time.sleep)
        c.time.sleep = lambda s: None

    def tearDown(self):
        self.c.main, self.c.time.sleep = self.orig

    def test_one_network_blip_is_retried(self):
        calls = []

        def flaky():
            calls.append(1)
            if len(calls) == 1:
                raise TimeoutError("The read operation timed out")
            return 0
        self.c.main = flaky
        self.assertEqual(self.c.main_with_retry(), 0)
        self.assertEqual(len(calls), 2)

    def test_persistent_failure_still_raises(self):
        def down():
            raise TimeoutError("down")
        self.c.main = down
        with self.assertRaises(TimeoutError):
            self.c.main_with_retry()

    def test_logic_error_not_retried(self):
        calls = []

        def bug():
            calls.append(1)
            raise KeyError("items")
        self.c.main = bug
        with self.assertRaises(KeyError):
            self.c.main_with_retry()
        self.assertEqual(len(calls), 1)


if __name__ == "__main__":
    unittest.main()
