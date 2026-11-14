import os, sys, tempfile, unittest

sys.path.insert(0, os.path.dirname(__file__))
import claude_usage_alert as cua
import claude_usage_alert


def usage(pct, resets='2026-11-17T13:00:00+00:00'):
    return {'seven_day': {'utilization': pct, 'resets_at': resets}}


class DecideTest(unittest.TestCase):
    def setUp(self):
        self.state = tempfile.mktemp()

    def tearDown(self):
        if os.path.exists(self.state):
            os.remove(self.state)

    def test_below_threshold_silent(self):
        self.assertIsNone(cua.decide(usage(44), self.state))

    def test_crossing_80_alerts_once(self):
        msg = cua.decide(usage(81), self.state)
        self.assertIn('19%', msg)
        self.assertIsNone(cua.decide(usage(83), self.state))

    def test_next_level_alerts_again(self):
        cua.decide(usage(81), self.state)
        self.assertIsNotNone(cua.decide(usage(91), self.state))

    def test_jittery_resets_at_alerts_once(self):
        # API returns resets_at with drifting sub-second noise (bug 13-14.11: 59 repeats)
        self.assertIsNotNone(cua.decide(usage(80, '2026-11-17T13:00:00.475765+00:00'), self.state))
        self.assertIsNone(cua.decide(usage(80, '2026-11-17T12:59:59.944639+00:00'), self.state))
        self.assertIsNone(cua.decide(usage(83, '2026-11-17T13:00:00.179418+00:00'), self.state))

    def test_manual_reset_rearms_alerts(self):
        # Tatyana pressed "full reset": same resets_at, usage drops to ~1%
        self.assertIsNotNone(cua.decide(usage(91), self.state))
        self.assertIsNone(cua.decide(usage(1), self.state))
        self.assertIsNotNone(cua.decide(usage(81), self.state))

    def test_new_week_resets(self):
        cua.decide(usage(95), self.state)
        self.assertIsNotNone(cua.decide(usage(85, resets='2026-11-24T13:00:00+00:00'), self.state))



class FiveHourTest(unittest.TestCase):
    def test_alerts_once_per_window(self):
        st = tempfile.mktemp()
        u = {'five_hour': {'utilization': 90, 'resets_at': '2026-11-12T18:30:00+00:00'}}
        self.assertIn('Сброс Fable', claude_usage_alert.decide_5h(u, st))
        self.assertIsNone(claude_usage_alert.decide_5h(u, st))
        os.remove(st)

    def test_quiet_below_level(self):
        st = tempfile.mktemp()
        self.assertIsNone(claude_usage_alert.decide_5h({'five_hour': {'utilization': 40, 'resets_at': 'x'}}, st))


if __name__ == '__main__':
    unittest.main()
