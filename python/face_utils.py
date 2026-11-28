"""Shared image-processing helpers: detection and preprocessing."""
import cv2

import config

_cascade = cv2.CascadeClassifier(
    cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
)
if _cascade.empty():
    raise SystemExit(
        "Haar cascade not found. Reinstall OpenCV: pip install --force-reinstall opencv-contrib-python"
    )
_clahe =cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))


def to_gray(frame):
    """Grayscale + CLAHE contrast normalization (helps with uneven classroom lighting)."""
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY) if frame.ndim == 3 else frame
    return _clahe.apply(gray)


def detect_faces(gray):
    """Return a list of (x, y, w, h) face boxes."""
    faces = _cascade.detectMultiScale(
        gray,
        scaleFactor=1.1,
        minNeighbors=6,
        minSize=config.MIN_FACE_SIZE,
    )
    return list(faces)


def crop_face(gray, box, margin=0.1):
    """Crop a face with a small margin, resized to config.FACE_SIZE."""
    x, y, w, h = box
    mx, my = int(w * margin), int(h * margin)
    x0, y0 = max(0, x - mx), max(0, y - my)
    x1, y1 = min(gray.shape[1], x + w + mx), min(gray.shape[0], y + h + my)
    face = gray[y0:y1, x0:x1]
    face = cv2.resize(face, config.FACE_SIZE)
    return cv2.GaussianBlur(face, (3, 3), 0)  # light denoise of JPEG artifacts


def largest_face(faces):
    return max(faces, key=lambda b: b[2] * b[3]) if faces else None


def check_contrib():
    if not hasattr(cv2, "face"):
        raise SystemExit(
            "cv2.face not found. Install the contrib build:\n"
            "  pip uninstall opencv-python\n"
            "  pip install opencv-contrib-python"
        )
