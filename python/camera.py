"""Camera sources: ESP32-CAM (stream or snapshot polling) or a local webcam.

A background thread always keeps the most recent frame, so slow face
processing never builds up lag from buffered frames.
"""
import threading
import time
import urllib.request

import cv2
import numpy as np

import config


class Camera:
    def __init__(self, camera_type=None, ip=None, mode=None, webcam_index=None):
        self.camera_type = camera_type or config.CAMERA_TYPE
        self.ip = ip or config.ESP32_IP
        self.mode = mode or config.ESP32_MODE
        self.webcam_index = config.WEBCAM_INDEX if webcam_index is None else webcam_index

        self._frame = None
        self._lock = threading.Lock()
        self._running = False
        self._thread = None
        self._cap = None
        self.connected = False

    # ---------- public API ----------
    def start(self):
        self._running = True
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()
        # Wait up to 10 s for the first frame
        deadline = time.time() + 10
        while self._frame is None and time.time() < deadline:
            time.sleep(0.1)
        if self._frame is None:
            print(f"[camera] WARNING: no frames yet from {self.describe()}")
        return self

    def read(self):
        with self._lock:
            return None if self._frame is None else self._frame.copy()

    def stop(self):
        self._running = False
        if self._thread:
            self._thread.join(timeout=2)
        if self._cap is not None:
            self._cap.release()

    def describe(self):
        if self.camera_type == "webcam":
            return f"webcam #{self.webcam_index}"
        if self.mode == "stream":
            return f"http://{self.ip}:81/stream"
        return f"http://{self.ip}/capture"

    def __enter__(self):
        return self.start()

    def __exit__(self, *exc):
        self.stop()

    # ---------- internals ----------
    def _set_frame(self, frame):
        with self._lock:
            self._frame = frame
        self.connected = True

    def _loop(self):
        if self.camera_type == "esp32" and self.mode == "capture":
            self._snapshot_loop()
        else:
            self._videocapture_loop()

    def _open_capture(self):
        if self.camera_type == "webcam":
            return cv2.VideoCapture(self.webcam_index)
        return cv2.VideoCapture(f"http://{self.ip}:81/stream")

    def _videocapture_loop(self):
        while self._running:
            self._cap = self._open_capture()
            if not self._cap.isOpened():
                self.connected = False
                print(f"[camera] cannot open {self.describe()}, retrying in 3 s...")
                time.sleep(3)
                continue
            print(f"[camera] connected to {self.describe()}")
            failures = 0
            while self._running:
                ok, frame = self._cap.read()
                if ok and frame is not None:
                    failures = 0
                    self._set_frame(frame)
                else:
                    failures += 1
                    if failures > 30:
                        print("[camera] stream lost, reconnecting...")
                        self.connected = False
                        break
                    time.sleep(0.05)
            self._cap.release()

    def _snapshot_loop(self):
        url = f"http://{self.ip}/capture"
        print(f"[camera] polling {url}")
        while self._running:
            try:
                with urllib.request.urlopen(url, timeout=5) as resp:
                    data = np.frombuffer(resp.read(), dtype=np.uint8)
                frame = cv2.imdecode(data, cv2.IMREAD_COLOR)
                if frame is not None:
                    self._set_frame(frame)
            except Exception as exc:  # network hiccup: keep trying
                self.connected = False
                print(f"[camera] snapshot error: {exc}; retrying...")
                time.sleep(1)
