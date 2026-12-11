import tempfile
import unittest
from datetime import datetime
from unittest.mock import patch
from monitor import Monitor, Measurement
from alarm import Alarm
from data_store import Store, DEFAULTS, BreakTimer, validate
from desktop import persist_delta

class DesktopLogicTests(unittest.TestCase):
    def test_presence_posture_and_tracking_gap(self):
        m = Monitor(calibration_seconds=0, posture_delay=1, distance_delay=3)
        good = Measurement(100, 0, 0, 0)
        bad = Measurement(130, 20, 0, 0)
        for i in range(15):
            m.update(good, i * .1)
        m.update(bad, 2)
        m.update(bad, 3)
        self.assertEqual(m.bad_seconds, 1)
        self.assertEqual(m.posture_alert_count, 1)
        self.assertEqual(m.distance_alert_count, 0)
        before = m.present_seconds
        m.update(None, 4)
        m.update(good, 5)
        self.assertEqual(m.present_seconds, before)
        m.update(good, 100)
        self.assertEqual(m.present_seconds, before)
        m.reset_calibration()
        self.assertEqual(m.bad_seconds, 1)

    @patch('alarm.winsound')
    def test_alarm_burst_gap_and_immediate_stop(self, sound):
        a = Alarm(duration=2, interval=3)
        a.update(True, 0)
        self.assertEqual(a.count, 1)
        a.update(True, 1)
        self.assertEqual(a.count, 1)
        a.update(True, 2)
        self.assertIsNone(a.until)
        a.update(True, 4.9)
        self.assertEqual(a.count, 1)
        a.update(True, 5)
        self.assertEqual(a.count, 2)
        a.update(False, 5.1)
        self.assertIsNone(a.until)
        sound.PlaySound.assert_called_with(None, 0)
        a.enabled = False
        a.update(True, 6)
        self.assertEqual(a.count, 2)

    def test_break_reset_and_repeat(self):
        b = BreakTimer(1, 10)
        self.assertFalse(b.update(59, True))
        self.assertTrue(b.update(1, True))
        self.assertFalse(b.update(30, True))
        b.update(10, False)
        self.assertEqual(b.elapsed, 0)

    def test_settings_validation_and_recovery(self):
        for value in ('nan', 'inf', -1):
            with self.assertRaises(ValueError):
                validate(dict(DEFAULTS, duration=value))
        with self.assertRaises(ValueError):
            validate(dict(DEFAULTS, camera=1.5))
        with tempfile.TemporaryDirectory() as tmp:
            s = Store(tmp)
            s.save(dict(DEFAULTS, posture_delay=8))
            self.assertEqual(Store(tmp).load()[0]['posture_delay'], 8)
            s.path.write_text('{broken', encoding='utf-8')
            values, warning = s.load()
            self.assertEqual(values, DEFAULTS)
            self.assertTrue(warning)

    def test_history_midnight_and_reopen(self):
        with tempfile.TemporaryDirectory() as tmp:
            s = Store(tmp)
            previous = dict.fromkeys(('present', 'good', 'bad', 'close_time', 'distance_alerts', 'posture_alerts', 'alarms', 'breaks'), 0)
            current = dict(previous, present=4, bad=2, posture_alerts=1)
            persist_delta(s, previous, current, datetime(2026, 12, 11, 23, 59, 58), datetime(2026, 12, 12, 0, 0, 2))
            rows = Store(tmp).history()
            self.assertEqual(len(rows), 2)
            self.assertEqual(rows[0][1], 2)
            self.assertEqual(rows[1][1], 2)
            self.assertEqual(rows[0][6], 1)
            self.assertEqual(rows[1][6], 0)

if __name__ == '__main__':
    unittest.main()
