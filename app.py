"""Webcam UI using MediaPipe Tasks Face and Pose Landmarkers."""
import argparse
import math
from pathlib import Path
import time
import urllib.request

import cv2
import mediapipe as mp
import numpy as np

from monitor import Measurement, Monitor
from alarm import Alarm


MODEL_URLS = {
    "face_landmarker.task": "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task",
    "pose_landmarker_lite.task": "https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/1/pose_landmarker_lite.task",
}


def prepare_models(directory):
    directory.mkdir(parents=True, exist_ok=True)
    for name, url in MODEL_URLS.items():
        target = directory / name
        if target.is_file():
            continue
        print(f"Downloading {name} ...")
        temporary = target.with_suffix(".download")
        try:
            urllib.request.urlretrieve(url, temporary)
            temporary.replace(target)
        finally:
            temporary.unlink(missing_ok=True)


def measure(face_result, pose_result, frame):
    if not face_result.face_landmarks or not pose_result.pose_landmarks:
        return None
    face = face_result.face_landmarks[0]
    pose = pose_result.pose_landmarks[0]
    if any((pose[i].visibility or 0) < 0.6 or (pose[i].presence or 0) < 0.6
           for i in (0, 11, 12)):
        return None
    h, w = frame.shape[:2]

    def point(p):
        return np.array([p.x * w, p.y * h], dtype=float)

    # Outer eye corners: Face Mesh indices 33 and 263.
    eye_a, eye_b = sorted((point(face[33]), point(face[263])), key=lambda p: p[0])
    shoulder_a, shoulder_b = sorted((point(pose[11]), point(pose[12])), key=lambda p: p[0])
    nose = point(pose[0])
    points = (eye_a, eye_b, shoulder_a, shoulder_b, nose)
    if any(not np.isfinite(p).all() or not (0 <= p[0] < w and 0 <= p[1] < h) for p in points):
        return None
    eye_distance = float(np.linalg.norm(eye_b - eye_a))
    shoulder_width = float(np.linalg.norm(shoulder_b - shoulder_a))
    if eye_distance < 5 or shoulder_width < 20:
        return None

    def angle(a, b):
        delta = b - a
        return math.degrees(math.atan2(delta[1], delta[0]))

    for a, b in ((eye_a, eye_b), (shoulder_a, shoulder_b)):
        cv2.line(frame, tuple(a.astype(int)), tuple(b.astype(int)), (255, 200, 0), 2)
    for p in points:
        cv2.circle(frame, tuple(p.astype(int)), 4, (0, 220, 255), -1)
    center = (shoulder_a + shoulder_b) / 2
    return Measurement(eye_distance, angle(eye_a, eye_b), angle(shoulder_a, shoulder_b),
                       float((nose[0] - center[0]) / shoulder_width))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--camera", type=int, default=0)
    parser.add_argument("--models-dir", type=Path, default=Path(__file__).parent / "models")
    parser.add_argument("--distance-ratio", type=float, default=1.20)
    parser.add_argument("--mute", action="store_true", help="Disable alarm sound")
    args = parser.parse_args()
    if args.distance_ratio <= 1:
        parser.error("--distance-ratio must be greater than 1")
    prepare_models(args.models_dir)
    vision = mp.tasks.vision
    base = mp.tasks.BaseOptions
    monitor = Monitor(distance_ratio=args.distance_ratio)
    alarm = Alarm(enabled=not args.mute)
    cap = cv2.VideoCapture(args.camera)
    started = time.monotonic()
    last_timestamp = -1
    try:
        if not cap.isOpened():
            raise RuntimeError("Cannot open webcam. Check camera permissions or --camera 1.")
        with vision.FaceLandmarker.create_from_options(vision.FaceLandmarkerOptions(
            base_options=base(model_asset_path=str(args.models_dir / "face_landmarker.task")),
            running_mode=vision.RunningMode.VIDEO, num_faces=1,
        )) as face, vision.PoseLandmarker.create_from_options(vision.PoseLandmarkerOptions(
            base_options=base(model_asset_path=str(args.models_dir / "pose_landmarker_lite.task")),
            running_mode=vision.RunningMode.VIDEO, num_poses=1,
        )) as pose:
            while True:
                ok, frame = cap.read()
                if not ok:
                    raise RuntimeError("Webcam frame capture failed.")
                frame = cv2.flip(frame, 1)
                timestamp = max(last_timestamp + 1, int((time.monotonic() - started) * 1000))
                last_timestamp = timestamp
                rgb = mp.Image(image_format=mp.ImageFormat.SRGB,
                               data=cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
                measurement = measure(face.detect_for_video(rgb, timestamp),
                                      pose.detect_for_video(rgb, timestamp), frame)
                status = monitor.update(measurement, time.monotonic())
                alarm.update(monitor.distance_alert.active or monitor.posture_alert.active,
                             time.monotonic())
                color = (0, 0, 255) if monitor.distance_alert.active or monitor.posture_alert.active else (0, 255, 0)
                lines = status.split(" | ")
                if measurement:
                    lines.append(f"Eye distance: {measurement.eye_distance:.1f} px")
                lines.append("Q: quit   R: recalibrate")
                for index, line in enumerate(lines):
                    y = 30 + index * 30
                    cv2.putText(frame, line, (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 0), 4)
                    cv2.putText(frame, line, (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 1)
                cv2.imshow("Desk Sense Monitor", frame)
                key = cv2.waitKey(1) & 0xFF
                if key in (ord("q"), ord("Q")) or cv2.getWindowProperty("Desk Sense Monitor", cv2.WND_PROP_VISIBLE) < 1:
                    break
                if key in (ord("r"), ord("R")):
                    monitor.reset_calibration()
                    alarm.update(False, time.monotonic())
    except KeyboardInterrupt:
        pass
    finally:
        alarm.close()
        cap.release()
        cv2.destroyAllWindows()
        average = monitor.distance_sum / monitor.distance_count if monitor.distance_count else 0
        print("\n--- Session Summary ---")
        print(f"Total session time: {time.monotonic() - started:.1f} seconds")
        print(f"Total alerts count: {monitor.alert_count}")
        print(f"Average eye-corner distance: {average:.2f} px")
        print(f"Maximum eye-corner distance: {monitor.distance_max:.2f} px")


if __name__ == "__main__":
    main()
