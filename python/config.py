"""Central configuration for the Smart Attendance System."""
from pathlib import Path

# ---------------- Camera ----------------
# "esp32"  -> use the ESP32-CAM over WiFi
# "webcam" -> use a local USB/laptop webcam (handy for testing)
CAMERA_TYPE = "esp32"

ESP32_IP = "192.168.1.50"        # printed on the ESP32-CAM serial monitor
# "stream"  -> MJPEG stream on :81/stream (smooth, needs good WiFi)
# "capture" -> poll /capture snapshots (more robust on weak WiFi)
ESP32_MODE = "stream"
WEBCAM_INDEX = 0

# ---------------- Paths ----------------
BASE_DIR = Path(__file__).resolve().parent
DATASET_DIR = BASE_DIR / "dataset"            # dataset/<id>_<name>/*.jpg
MODEL_DIR = BASE_DIR / "model"
MODEL_FILE = MODEL_DIR / "lbph_model.yml"
LABELS_FILE = MODEL_DIR / "labels.json"
ATTENDANCE_DIR = BASE_DIR / "attendance"       # attendance/YYYY-MM-DD.csv

# ---------------- Face processing ----------------
FACE_SIZE = (200, 200)          # every face crop is resized to this
MIN_FACE_SIZE = (80, 80)        # ignore faces smaller than this (too far away)
SAMPLES_PER_PERSON = 60         # images captured during registration

# LBPH "confidence" is a distance: LOWER = better match.
# 0-50 excellent, 50-70 good, >80 usually a stranger. Tune for your lighting.
RECOGNITION_THRESHOLD = 70.0

# A person must be recognized in this many consecutive frames before
# attendance is marked - prevents one-off misidentifications.
CONFIRM_FRAMES = 5

# Process every Nth frame for recognition (raise on slow machines)
PROCESS_EVERY_N_FRAMES = 2
