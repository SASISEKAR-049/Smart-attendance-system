"""Train the LBPH face recognizer on everything in dataset/.

Usage:
    python train_model.py
"""
import json

import cv2
import numpy as np

import config
from face_utils import check_contrib


def load_dataset():
    faces, labels, names = [], [], {}
    if not config.DATASET_DIR.exists():
        raise SystemExit("No dataset/ folder. Register people first with register_face.py")

    for person in sorted(config.DATASET_DIR.iterdir()):
        if not person.is_dir() or "_" not in person.name:
            continue
        pid_str, name = person.name.split("_", 1)
        if not pid_str.isdigit():
            print(f"Skipping folder with non-numeric ID: {person.name}")
            continue
        pid = int(pid_str)
        names[pid] = name.replace("_", " ")
        n = 0
        for img_path in person.glob("*.jpg"):
            img = cv2.imread(str(img_path), cv2.IMREAD_GRAYSCALE)
            if img is None:
                continue
            if img.shape[::-1] != config.FACE_SIZE:
                img = cv2.resize(img, config.FACE_SIZE)
            faces.append(img)
            labels.append(pid)
            # Augment with horizontal flips if not already provided
            if not img_path.stem.endswith("_flip"):
                faces.append(cv2.flip(img, 1))
                labels.append(pid)
            n += 1
        print(f"  {pid:>5}  {names[pid]:<25} {n} images")
    return faces, np.array(labels, dtype=np.int32), names


def main():
    check_contrib()
    print("Loading dataset...")
    faces, labels, names = load_dataset()
    if len(names) == 0:
        raise SystemExit("Dataset is empty.")

    print(f"Training on {len(faces)} images of {len(names)} people...")
    recognizer = cv2.face.LBPHFaceRecognizer_create(radius=1, neighbors=8, grid_x=8, grid_y=8)
    recognizer.train(faces, labels)

    config.MODEL_DIR.mkdir(parents=True, exist_ok=True)
    recognizer.write(str(config.MODEL_FILE))
    with open(config.LABELS_FILE, "w") as f:
        json.dump({str(k): v for k, v in names.items()}, f, indent=2)
    print(f"Model saved to {config.MODEL_FILE}")
    print(f"Labels saved to {config.LABELS_FILE}")


if __name__ == "__main__":
    main()
