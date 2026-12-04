import datetime, os, tempfile, unittest
from unittest import mock

import manual_reminders as mr

PERM = mr.PERM
T = """# Ручные дела

| Дата | Время (Пермь) | Площадка | Что сделать | Текст | Файл | Статус |
|---|---|---|---|---|---|---|
| 2026-11-26 | 10:00 | Инстаграм | Сторис с анонсом | Привет! Скоро эфир | /x/a.png | ждёт |
| 2026-11-26 | 12:30 | ВК | Пост в ленту | {txt} |  | ждёт |
| 2026-11-26 | 09:00 | ТГ | Закрепить пост | Закрепи пост про пробник |  | отправлено 26.11 09:00 |
| 2026-11-27 | 10:00 | Инстаграм | Рилс | Текст | /x/v.mp4, /x/b.jpg | ждёт |
"""


def at(d, hm):
    h, m = map(int, hm.split(":"))
    return datetime.datetime(2026, 11, d, h, m, tzinfo=PERM)


class Parse(unittest.TestCase):
    def test_rows(self):
        rows = list(mr.rows(T))
        self.assertEqual(len(rows), 4)
        self.assertEqual(rows[0]["place"], "Инстаграм")
        self.assertEqual(rows[0]["files"], ["/x/a.png"])
        self.assertEqual(rows[3]["files"], ["/x/v.mp4", "/x/b.jpg"])
        self.assertEqual(rows[1]["files"], [])
        self.assertEqual(rows[0]["when"], at(26, "10:00"))

    def test_bad_lines_ignored(self):
        bad = "| 26.11 | 10:00 | ВК | x | y | | ждёт |\n| 2026-11-26 | 25:99 | ВК | x | y | | ждёт |\n"
        self.assertEqual(list(mr.rows(bad)), [])


class Due(unittest.TestCase):
    def test_not_yet(self):
        self.assertEqual(mr.due(T, at(26, "09:59")), ([], []))

    def test_due_and_sent_skipped(self):
        send, skip = mr.due(T, at(26, "10:02"))
        self.assertEqual([r["what"] for r in send], ["Сторис с анонсом"])
        self.assertEqual(skip, [])

    def test_too_old_is_missed(self):
        send, skip = mr.due(T, at(26, "17:00"))
        self.assertEqual([r["what"] for r in send], ["Пост в ленту"])
        self.assertEqual([r["what"] for r in skip], ["Сторис с анонсом"])


class Today(unittest.TestCase):
    def test_today_block(self):
        block = mr.today_block(T, datetime.date(2026, 11, 26))
        self.assertIn("Руками сегодня", block)
        self.assertIn("09:00 ТГ — Закрепить пост (уже напомнила)", block)
        self.assertLess(block.index("09:00"), block.index("10:00"))
        self.assertIn("12:30 ВК — Пост в ленту", block)
        self.assertNotIn("Рилс", block)

    def test_today_empty(self):
        self.assertEqual(mr.today_block(T, datetime.date(2026, 11, 28)), "")


class Text(unittest.TestCase):
    def test_text_from_file(self):
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f:
            f.write("Длинный пост\nв две строки")
        try:
            r = list(mr.rows(T.replace("{txt}", f.name)))[1]
            self.assertEqual(mr.post_text(r), "Длинный пост\nв две строки")
        finally:
            os.unlink(f.name)

    def test_inline_text(self):
        r = next(mr.rows(T))
        self.assertEqual(mr.post_text(r), "Привет! Скоро эфир")

    def test_plan_single(self):
        r = next(mr.rows(T))
        self.assertEqual(mr.plan([r]), [
            ("text", "Руками сейчас (10:00):\n- Инстаграм — Сторис с анонсом\nТекст и файлы — ниже."),
            ("text", "Привет! Скоро эфир"),
            ("file", "/x/a.png"),
        ])


G = """| 2026-11-25 | 12:05 | ВК | Сторис с рилсом | Текст для всех | /x/r.mp4 | ждёт |
| 2026-11-25 | 12:05 | ТГ | Сторис с рилсом | Текст для всех | /x/r.mp4 | ждёт |
| 2026-11-25 | 12:05 | МАКС | Сторис без текста |  | /x/r.mp4, /x/c.jpg | ждёт |
| 2026-11-25 | 12:05 | Инстаграм | Пост | Другой текст |  | ждёт |
| 2026-11-25 | 18:00 | ВК | Позже | x |  | ждёт |
"""


class Group(unittest.TestCase):
    def test_same_time_one_notice_no_duplicates(self):
        p = mr.plan([r for r in mr.rows(G) if r["when"] == at(25, "12:05")])
        head = p[0][1]
        for s in ("- ВК — Сторис с рилсом", "- ТГ — Сторис с рилсом", "- МАКС — Сторис без текста", "- Инстаграм — Пост"):
            self.assertIn(s, head)
        texts = [v for k, v in p[1:] if k == "text"]
        self.assertEqual(texts, ["Для ВК, ТГ:\nТекст для всех", "Для Инстаграм:\nДругой текст"])
        self.assertEqual([v for k, v in p if k == "file"], ["/x/r.mp4", "/x/c.jpg"])

    def test_groups_by_time(self):
        groups = mr.groups(list(mr.rows(G)))
        self.assertEqual([len(g) for g in groups], [4, 1])

    def test_run_sends_group_once(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "RUKAMI.md")
            open(path, "w").write(G)
            calls = []
            with mock.patch.object(mr, "send_group", side_effect=lambda g: calls.append(len(g))):
                mr.run(path, at(25, "12:06"))
            self.assertEqual(calls, [4])
            self.assertEqual(open(path).read().count("отправлено 25.11 12:06"), 4)


class Status(unittest.TestCase):
    def test_set_status_only_that_row(self):
        r = next(mr.rows(T))
        out = mr.set_status(T, r, "отправлено 26.11 10:02")
        self.assertIn("| /x/a.png | отправлено 26.11 10:02 |", out)
        self.assertEqual(out.count("| ждёт |"), T.count("| ждёт |") - 1)


class Run(unittest.TestCase):
    def test_run_sends_and_marks(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "RUKAMI.md")
            open(path, "w").write(T)
            sent = []
            with mock.patch.object(mr, "send_group", side_effect=lambda g: sent.extend(r["what"] for r in g)):
                mr.run(path, at(26, "10:02"))
                mr.run(path, at(26, "10:07"))  # second tick must not resend
            self.assertEqual(sent, ["Сторис с анонсом"])
            self.assertIn("отправлено 26.11 10:02", open(path).read())

    def test_run_failure_marks_error(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "RUKAMI.md")
            open(path, "w").write(T)
            with mock.patch.object(mr, "send_group", side_effect=RuntimeError("no file /x/a.png")):
                mr.run(path, at(26, "10:02"))
            self.assertIn("ошибка: no file /x/a.png", open(path).read())

    def test_run_marks_missed(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "RUKAMI.md")
            open(path, "w").write(T)
            with mock.patch.object(mr, "send_group"):
                mr.run(path, at(26, "23:00"))
            self.assertIn("пропущено", open(path).read())


class Kind(unittest.TestCase):
    def test_media_kind(self):
        self.assertEqual(mr.media_kind("/a/b.PNG"), "photo")
        self.assertEqual(mr.media_kind("/a/b.mp4"), "video")
        self.assertEqual(mr.media_kind("/a/b.pdf"), "document")


if __name__ == "__main__":
    unittest.main()
