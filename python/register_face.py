"""Register a new person by capturing face samples from the camera.

Usage:
    python register_face.py --id 101 --name "Asha Verma"
    python register_face.py --id 102 --name "Rahul" --webcam
    python register_face.py --id 103 --name "Neha" --from-folder path/to/photos

Images are saved to dataset/<id>_<name>/. Run train_model.py afterwards.
"""
import argparse
import re
import time
from pathlib import Path

import cv2

import config
from camera import Camera
from face_utils import crop_face, detect_faces, largest_face, to_gray


def person_dir(pid, name):
    safe = re.sub(r"[^A-Za-z0-9]+", "_", name.strip()).strip("_")
    d = config.DATASET_DIR / f"{pid}_{safe}"
    d.mkdir(parents=True, exist_ok=True)
    return d


def from_folder(folder, out_dir):
    saved = 0
    for p in sorted(Path(folder).iterdir()):
        if p.suffix.lower() not in {".jpg", ".jpeg", ".png", ".bmp"}:
            continue
        img = cv2.imread(str(p))
        if img is None:
            continue
        gray = to_gray(img)
        box = largest_face(detect_faces(gray))
        if box is None:
            print(f"  no face in {p.name}, skipped")
            continue
        face = crop_face(gray, box)
        cv2.imwrite(str(out_dir / f"img_{saved:03d}.jpg"), face)
        cv2.imwrite(str(out_dir / f"img_{saved:03d}_flip.jpg"), cv2.flip(face, 1))
        saved += 2
    print(f"Saved {saved} face images (incl. mirrored) to {out_dir}")


def from_camera(out_dir, samples, webcam):
    cam = Camera(camera_type="webcam") if webcam else Camera()
    existing = len(list(out_dir.glob("*.jpg")))
    count = 0
    last_save = 0.0
    print("Look at the camera. Slowly turn your head a little left/right/up/down.")
    print("Press 'q' to stop early.")

    with cam:
        while count < samples:
            frame = cam.read()
            if frame is None:
                time.sleep(0.05)
                continue
            gray = to_gray(frame)
            faces = detect_faces(gray)
            box = largest_face(faces)
            if box is not None:
                x, y, w, h = box
                cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 255, 0), 2)
                # Space samples out so we get varied poses, not 60 identical frames
                if time.time() - last_save > 0.15:
                    face = crop_face(gray, box)
                    cv2.imwrite(str(out_dir / f"img_{existing + count:03d}.jpg"), face)
                    count += 1
                    last_save = time.time()
            if len(faces) > 1:
                cv2.putText(frame, "Multiple faces - only one person please!", (10, 60),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)

            bar = int(frame.shape[1] * count / samples)
            cv2.rectangle(frame, (0, frame.shape[0] - 12), (bar, frame.shape[0]), (0, 200, 0), -1)
            cv2.putText(frame, f"Samples: {count}/{samples}", (10, 30),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 255), 2)
            cv2.imshow("Register Face", frame)
            if cv2.waitKey(1) & 0xFF == ord("q"):
                break
    cv2.destroyAllWindows()
    print(f"Saved {count} samples to {out_dir}")


def main():
    ap = argparse.ArgumentParser(description="Register a person's face")
    ap.add_argument("--id", required=True, type=int, help="numeric student/employee ID")
    ap.add_argument("--name", required=True)
    ap.add_argument("--samples", type=int, default=config.SAMPLES_PER_PERSON)
    ap.add_argument("--webcam", action="store_true", help="use local webcam instead of ESP32-CAM")
    ap.add_argument("--from-folder", help="import existing photos instead of using the camera")
    args = ap.parse_args()

    # Prevent the same ID being reused for a different name
    expected = f"{args.id}_" + re.sub(r"[^A-Za-z0-9]+", "_", args.name.strip()).strip("_")
    if config.DATASET_DIR.exists():
        for d in config.DATASET_DIR.glob(f"{args.id}_*"):
            if d.is_dir() and d.name != expected:
                raise SystemExit(f"ID {args.id} is already used by '{d.name}'. Pick another ID.")

    out_dir = person_dir(args.id, args.name)
    if args.from_folder:
        from_folder(args.from_folder, out_dir)
    else:
        from_camera(out_dir, args.samples, args.webcam)
    print("Next step: python train_model.py")


if __name__ == "__main__":
    main()
