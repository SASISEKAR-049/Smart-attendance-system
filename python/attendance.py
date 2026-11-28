"""Real-time attendance: recognize faces from the ESP32-CAM and log them.

Usage:
    python attendance.py            # ESP32-CAM (settings in config.py)
    python attendance.py --webcam   # local webcam for testing
    python attendance.py --ip 192.168.1.77 --mode capture

Keys: q = quit, s = save screenshot
Attendance is written to attendance/YYYY-MM-DD.csv (one row per person per day).
"""
import argparse
import csv
import json
import time
from collections import defaultdict
from datetime import datetime

import cv2

import config
from camera import Camera
from face_utils import check_contrib, crop_face, detect_faces, to_gray


class AttendanceLog:
    FIELDS = ["ID", "Name", "Date", "Time", "Confidence"]

    def __init__(self):
        config.ATTENDANCE_DIR.mkdir(parents=True, exist_ok=True)
        self.date = None
        self.marked = {}
        self._roll_day()

    @property
    def path(self):
        return config.ATTENDANCE_DIR / f"{self.date}.csv"

    def _roll_day(self):
        today = datetime.now().strftime("%Y-%m-%d")
        if today == self.date:
            return
        self.date = today
        self.marked = {}
        if self.path.exists():  # resume after restart without duplicates
            with open(self.path, newline="") as f:
                for row in csv.DictReader(f):
                    self.marked[int(row["ID"])] = row["Time"]
        else:
            with open(self.path, "w", newline="") as f:
                csv.writer(f).writerow(self.FIELDS)

    def mark(self, pid, name, confidence):
        self._roll_day()
        if pid in self.marked:
            return False
        now = datetime.now().strftime("%H:%M:%S")
        with open(self.path, "a", newline="") as f:
            csv.writer(f).writerow([pid, name, self.date, now, f"{confidence:.1f}"])
        self.marked[pid] = now
        print(f"[attendance] {now}  {pid}  {name}  (dist {confidence:.1f})")
        return True


def load_model():
    if not config.MODEL_FILE.exists():
        raise SystemExit("No trained model. Run register_face.py then train_model.py first.")
    recognizer = cv2.face.LBPHFaceRecognizer_create()
    recognizer.read(str(config.MODEL_FILE))
    with open(config.LABELS_FILE) as f:
        names = {int(k): v for k, v in json.load(f).items()}
    return recognizer, names


def draw_panel(frame, log, names, fps, connected):
    h = frame.shape[0]
    cv2.rectangle(frame, (0, 0), (frame.shape[1], 28), (40, 40, 40), -1)
    status = "LIVE" if connected else "RECONNECTING"
    cv2.putText(frame, f"{status} | FPS {fps:.1f} | Present: {len(log.marked)}/{len(names)} | {log.date}",
                (8, 19), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
    # Last 5 people marked
    recent = sorted(log.marked.items(), key=lambda kv: kv[1], reverse=True)[:5]
    for i, (pid, t) in enumerate(recent):
        cv2.putText(frame, f"{t}  {names.get(pid, pid)}", (8, h - 10 - i * 18),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)


def main():
    ap = argparse.ArgumentParser(description="Real-time face recognition attendance")
    ap.add_argument("--webcam", action="store_true")
    ap.add_argument("--ip", help="override ESP32-CAM IP")
    ap.add_argument("--mode", choices=["stream", "capture"], help="override ESP32 mode")
    ap.add_argument("--threshold", type=float, default=config.RECOGNITION_THRESHOLD)
    ap.add_argument("--headless", action="store_true", help="no display window (e.g. Raspberry Pi)")
    args = ap.parse_args()

    check_contrib()
    recognizer, names = load_model()
    log = AttendanceLog()
    print(f"Loaded model with {len(names)} people. Already present today: {len(log.marked)}")

    cam = Camera(camera_type="webcam") if args.webcam else Camera(ip=args.ip, mode=args.mode)
    streak = defaultdict(int)          # pid -> consecutive recognitions
    last_results = []                  # boxes/labels reused on skipped frames
    frame_no, fps, t_prev = 0, 0.0, time.time()

    with cam:
        try:
            while True:
                frame = cam.read()
                if frame is None:
                    time.sleep(0.05)
                    continue
                frame_no += 1

                if frame_no % config.PROCESS_EVERY_N_FRAMES == 0:
                    gray = to_gray(frame)
                    last_results = []
                    seen = set()
                    for box in detect_faces(gray):
                        pid, dist = recognizer.predict(crop_face(gray, box))
                        if dist <= args.threshold and pid in names:
                            seen.add(pid)
                            streak[pid] += 1
                            if streak[pid] >= config.CONFIRM_FRAMES:
                                log.mark(pid, names[pid], dist)
                            last_results.append((box, pid, dist))
                        else:
                            last_results.append((box, None, dist))
                    for pid in list(streak):
                        if pid not in seen:
                            streak[pid] = 0

                for (x, y, w, h), pid, dist in last_results:
                    if pid is None:
                        color, label = (0, 0, 255), f"Unknown ({dist:.0f})"
                    elif pid in log.marked:
                        color, label = (0, 200, 0), f"{names[pid]} - Present"
                    else:
                        color = (0, 200, 255)
                        label = f"{names[pid]} ({streak[pid]}/{config.CONFIRM_FRAMES})"
                    cv2.rectangle(frame, (x, y), (x + w, y + h), color, 2)
                    cv2.rectangle(frame, (x, y - 22), (x + w, y), color, -1)
                    cv2.putText(frame, label, (x + 4, y - 6),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)

                now = time.time()
                fps = 0.9 * fps + 0.1 * (1.0 / max(now - t_prev, 1e-6))
                t_prev = now

                if not args.headless:
                    draw_panel(frame, log, names, fps, cam.connected)
                    cv2.imshow("Smart Attendance", frame)
                    key = cv2.waitKey(1) & 0xFF
                    if key == ord("q"):
                        break
                    if key == ord("s"):
                        fn = f"snapshot_{datetime.now():%Y%m%d_%H%M%S}.jpg"
                        cv2.imwrite(fn, frame)
                        print(f"Saved {fn}")
        except KeyboardInterrupt:
            pass
    cv2.destroyAllWindows()

    absent = [f"{pid} {n}" for pid, n in sorted(names.items()) if pid not in log.marked]
    print(f"\nPresent: {len(log.marked)}/{len(names)}  ->  {log.path}")
    if absent:
        print("Absent: " + ", ".join(absent))


if __name__ == "__main__":
    main()
