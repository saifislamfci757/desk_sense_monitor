import unittest

from monitor import Measurement, Monitor


class MonitorTests(unittest.TestCase):
    def calibrated(self):
        monitor = Monitor(calibration_seconds=0)
        for i in range(15):
            monitor.update(Measurement(100, 0, 0, 0), i / 10)
        return monitor

    def test_sustained_alert_counts_episodes(self):
        monitor = self.calibrated()
        close = Measurement(130, 0, 0, 0)
        monitor.update(close, 2)
        monitor.update(close, 3.99)
        self.assertEqual(monitor.alert_count, 0)
        monitor.update(close, 4)
        monitor.update(close, 5)
        self.assertEqual(monitor.alert_count, 1)
        monitor.update(Measurement(100, 0, 0, 0), 6)
        monitor.update(close, 7)
        monitor.update(close, 9)
        self.assertEqual(monitor.alert_count, 2)

    def test_tracking_loss_resets_timer(self):
        monitor = self.calibrated()
        bad = Measurement(100, 15, 0, 0)
        monitor.update(bad, 2)
        monitor.update(None, 3)
        monitor.update(bad, 4)
        self.assertFalse(monitor.posture_alert.active)
        monitor.update(bad, 6)
        self.assertEqual(monitor.alert_count, 1)

    def test_recalibration_preserves_statistics(self):
        monitor = self.calibrated()
        monitor.reset_calibration()
        self.assertIsNone(monitor.reference)
        self.assertEqual(monitor.distance_count, 15)
        self.assertEqual(monitor.distance_max, 100)


if __name__ == "__main__":
    unittest.main()
