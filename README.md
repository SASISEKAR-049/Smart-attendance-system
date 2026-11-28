# Smart Attendance System (Python · OpenCV · ESP32-CAM)

Real-time facial-recognition attendance. An ESP32-CAM streams video over WiFi; a Python
program detects faces (Haar cascade), recognizes them (LBPH), and logs attendance to a
daily CSV file, once per person per day.

```
 ESP32-CAM ──WiFi (MJPEG / JPEG)──►  Python + OpenCV  ──►  attendance/2026-11-28.csv
 (capture)                          detect → preprocess → recognize → confirm → log
```

## Project layout
```
esp32cam/esp32cam_attendance/esp32cam_attendance.ino   ESP32-CAM firmware
python/config.py         all settings (camera IP, thresholds, paths)
python/camera.py         threaded ESP32 stream / snapshot / webcam reader with auto-reconnect
python/face_utils.py     detection, CLAHE lighting normalization, face cropping
python/register_face.py  enroll a person (camera or photo folder)
python/train_model.py    train the LBPH recognizer
python/attendance.py     live recognition + attendance logging
python/report.py         attendance % per person across all days
```

## 1. Hardware
- ESP32-CAM (AI-Thinker) + OV2640 camera
- USB-to-TTL programmer (FTDI) or ESP32-CAM-MB board
- 5 V / 2 A supply (weak power = brownout resets)

FTDI wiring for flashing: `5V→5V, GND→GND, TX→U0R, RX→U0T`, and **GPIO0→GND** while uploading.

## 2. Flash the ESP32-CAM
1. Arduino IDE → Boards Manager → install **esp32 by Espressif**.
2. Open `esp32cam_attendance.ino`, set `WIFI_SSID` and `WIFI_PASS`.
3. Tools → Board: **AI Thinker ESP32-CAM**, Partition: **Huge APP**.
4. Upload, then remove the GPIO0–GND jumper and press RESET.
5. Serial Monitor (115200) prints the IP, e.g. `http://192.168.1.50:81/stream`.
   Open `http://<ip>/` in a browser to check the camera.

## 3. Python setup
```bash
cd python
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt
```
Must be **opencv-contrib-python** (it provides `cv2.face`). If you have plain `opencv-python`
installed, uninstall it first.

Edit `config.py` → set `ESP32_IP` to the IP from the serial monitor.

## 4. Use it
```bash
# Enroll each person (look at the camera, move your head slightly)
python register_face.py --id 101 --name "Asha Verma"
python register_face.py --id 102 --name "Rahul Singh"
#   ...or from existing photos:  --from-folder photos/rahul
#   ...or test with a laptop camera: --webcam

# Train (re-run whenever you add people)
python train_model.py

# Take attendance
python attendance.py              # q = quit, s = screenshot
python attendance.py --webcam     # test without ESP32

# Summary report
python report.py --out summary.csv
```

Output `attendance/2026-11-28.csv`:
```
ID,Name,Date,Time,Confidence
101,Asha Verma,2026-11-28,09:02:14,42.3
102,Rahul Singh,2026-11-28,09:03:51,55.8
```

## How it works
| Stage | Technique |
|---|---|
| Capture | ESP32-CAM serves MJPEG (`:81/stream`) and snapshots (`/capture`); a background thread keeps only the newest frame, so there's no lag build-up |
| Preprocess | Grayscale → CLAHE contrast equalization → face crop with margin → resize 200×200 → Gaussian denoise |
| Detect | Haar cascade (`haarcascade_frontalface_default`), min face size filters far-away faces |
| Recognize | LBPH (Local Binary Pattern Histograms), trained with mirrored augmentation |
| Confirm | Person must match in 5 consecutive processed frames before being marked, which cuts false positives |
| Log | One row per person per day; resumes safely after restart; new file each day |

## Tuning
- **Strangers recognized as someone** → lower `RECOGNITION_THRESHOLD` (e.g. 60).
- **Registered people show "Unknown"** → raise it (e.g. 80), or register more samples in the
  same lighting as the classroom.
- **Laggy video** → `ESP32_MODE = "capture"`, or raise `PROCESS_EVERY_N_FRAMES`.
- **Dark room** → `http://<ip>/flash?on=1` turns on the onboard LED.

## Troubleshooting
| Problem | Fix |
|---|---|
| `Brownout detector was triggered` | Use a proper 5 V 2 A supply, short cable |
| `Camera init failed 0x105` | Reseat the camera ribbon cable; check board selection |
| `cv2.face not found` | `pip uninstall opencv-python && pip install opencv-contrib-python` |
| Python can't connect | PC and ESP32 must be on the same WiFi; open the stream URL in a browser to test |
