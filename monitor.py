"""Pure monitoring logic; measurements are relative, not physical centimetres."""
from dataclasses import dataclass
from statistics import median


@dataclass(frozen=True)
class Measurement:
    eye_distance: float
    head_angle: float
    shoulder_angle: float
    head_offset: float


def angle_delta(a: float, b: float) -> float:
    return abs((a - b + 180) % 360 - 180)


class SustainedAlert:
    def __init__(self, delay: float):
        self.delay = delay
        self.since = None
        self.active = False

    def update(self, bad: bool, now: float) -> bool:
        """Return True only on entry into a sustained alert episode."""
        if not bad:
            self.since = None
            self.active = False
            return False
        if self.since is None:
            self.since = now
        previous = self.active
        self.active = now - self.since >= self.delay
        return self.active and not previous


class Monitor:
    def __init__(self, calibration_seconds=3.0, distance_ratio=1.20,
                 posture_degrees=12.0, offset_threshold=0.15, alert_delay=2.0):
        self.calibration_seconds = calibration_seconds
        self.distance_ratio = distance_ratio
        self.posture_degrees = posture_degrees
        self.offset_threshold = offset_threshold
        self.distance_alert = SustainedAlert(alert_delay)
        self.posture_alert = SustainedAlert(alert_delay)
        self.alert_count = 0
        self.distance_sum = 0.0
        self.distance_count = 0
        self.distance_max = 0.0
        self.reset_calibration()

    def reset_calibration(self):
        self.reference = None
        self.samples = []
        self.calibration_start = None
        self.distance_alert.update(False, 0)
        self.posture_alert.update(False, 0)

    def update(self, measurement, now):
        if measurement is None:
            self.distance_alert.update(False, now)
            self.posture_alert.update(False, now)
            if self.reference is None:
                self.samples.clear()
                self.calibration_start = None
            return "Tracking lost - show face and both shoulders"

        self.distance_sum += measurement.eye_distance
        self.distance_count += 1
        self.distance_max = max(self.distance_max, measurement.eye_distance)
        if self.reference is None:
            if self.calibration_start is None:
                self.calibration_start = now
            self.samples.append(measurement)
            elapsed = now - self.calibration_start
            if elapsed < self.calibration_seconds or len(self.samples) < 15:
                return f"Calibration: sit upright and still ({elapsed:.1f}s)"
            self.reference = Measurement(*(median(getattr(s, field) for s in self.samples)
                                           for field in Measurement.__dataclass_fields__))
            self.samples.clear()

        ref = self.reference
        too_close = measurement.eye_distance > ref.eye_distance * self.distance_ratio
        bad_posture = (
            angle_delta(measurement.head_angle, ref.head_angle) > self.posture_degrees
            or angle_delta(measurement.shoulder_angle, ref.shoulder_angle) > self.posture_degrees
            or abs(measurement.head_offset - ref.head_offset) > self.offset_threshold
        )
        self.alert_count += int(self.distance_alert.update(too_close, now))
        self.alert_count += int(self.posture_alert.update(bad_posture, now))
        messages = []
        if self.distance_alert.active:
            messages.append("Distance Alert: Please sit back")
        if self.posture_alert.active:
            messages.append("Posture Alert: Adjust your posture")
        return " | ".join(messages) or "Safe Distance | Posture OK"
