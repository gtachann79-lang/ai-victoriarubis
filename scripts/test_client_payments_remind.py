import datetime, unittest
from client_payments_remind import messages

T = """| Клиент | Тариф | Сопровождение ₽/мес | Следующая оплата | Статус | Ссылка |
|---|---|---|---|---|---|
| Настя | Старт | 500 (старая) | 2026-12-05 | ждём | https://pay/1 |
| Оля | Пара | 2000 | 2026-12-05 | оплачено | https://pay/2 |
"""
D = datetime.date


class T_(unittest.TestCase):
    def test_three_days_before(self):
        m = messages(T, D(2026, 12, 2))
        self.assertEqual(len(m), 1)
        self.assertIn("Настя, 500 ₽", m[0])
        self.assertIn("https://pay/1", m[0])

    def test_due_day_and_overdue(self):
        self.assertIn("Сегодня", messages(T, D(2026, 12, 5))[0])
        self.assertIn("просрочена на 2", messages(T, D(2026, 12, 7))[0])

    def test_quiet_days_and_paid(self):
        self.assertEqual(messages(T, D(2026, 12, 1)), [])
        self.assertEqual(messages(T, D(2026, 12, 20)), [])


if __name__ == "__main__":
    unittest.main()
