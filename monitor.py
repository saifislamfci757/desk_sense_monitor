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
                 posture_degrees=12.0, offset_threshold=0.15, alert_delay=2.0,
                 distance_delay=None, posture_delay=None):
        self.calibration_seconds = calibration_seconds
        self.distance_ratio = distance_ratio
        self.posture_degrees = posture_degrees
        self.offset_threshold = offset_threshold
        self.distance_alert = SustainedAlert(alert_delay if distance_delay is None else distance_delay)
        self.posture_alert = SustainedAlert(alert_delay if posture_delay is None else posture_delay)
        self.distance_alert_count = self.posture_alert_count = 0
        self.present_seconds = self.good_seconds = self.bad_seconds = self.close_seconds = 0.0
        self.last_time = self.last_state = None
        self.alert_count = 0
        self.distance_sum = 0.0
        self.distance_count = 0
        self.distance_max = 0.0
        self.reset_calibration()

    def reset_calibration(self):
        self.last_state = None
        self.reference = None
        self.samples = []
        self.calibration_start = None
        self.distance_alert.update(False, 0)
        self.posture_alert.update(False, 0)

    def update(self, measurement, now):
        state = None
        if measurement is not None:
            ref = self.reference
            bad = ref is not None and (
                angle_delta(measurement.head_angle, ref.head_angle) > self.posture_degrees
                or angle_delta(measurement.shoulder_angle, ref.shoulder_angle) > self.posture_degrees
                or abs(measurement.head_offset - ref.head_offset) > self.offset_threshold)
            state = (ref is not None, bad, ref is not None and measurement.eye_distance > ref.eye_distance * self.distance_ratio)
        if self.last_time is not None:
            elapsed = now - self.last_time
            if elapsed > 2:
                self.distance_alert.update(False, now)
                self.posture_alert.update(False, now)
                if self.reference is None:
                    self.samples.clear()
                    self.calibration_start = None
            if 0 <= elapsed <= 2 and state is not None and self.last_state is not None:
                self.present_seconds += elapsed
                if state[0] and self.last_state[0]:
                    if state[1] == self.last_state[1]:
                        self.bad_seconds += elapsed if state[1] else 0
                        self.good_seconds += elapsed if not state[1] else 0
                    if state[2] and self.last_state[2]:
                        self.close_seconds += elapsed
        self.last_time, self.last_state = now, state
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
        self.distance_alert_count += int(self.distance_alert.update(too_close, now))
        self.posture_alert_count += int(self.posture_alert.update(bad_posture, now))
        self.alert_count = self.distance_alert_count + self.posture_alert_count
        messages = []
        if self.distance_alert.active:
            messages.append("Distance Alert: Please sit back")
        if self.posture_alert.active:
            messages.append("Posture Alert: Adjust your posture")
        return " | ".join(messages) or "Safe Distance | Posture OK"
