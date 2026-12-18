#!/usr/bin/env python3
"""Save a small contact sheet of YOLO labels overlaid on images for manual review."""
from __future__ import annotations
import argparse
import random
from pathlib import Path

import cv2


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=Path("data/yolo"))
    parser.add_argument("--split", choices=("train", "val", "test"), default="train")
    parser.add_argument("--count", type=int, default=10)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output", type=Path, default=Path("examples/label_review"))
    args = parser.parse_args()

    image_dir = args.dataset / "images" / args.split
    label_dir = args.dataset / "labels" / args.split
    images = sorted(p for p in image_dir.iterdir() if p.suffix.lower() in {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff"})
    if not images:
        raise FileNotFoundError(f"No images found in {image_dir}. Run prepare_data.py first.")
    rng = random.Random(args.seed)
    chosen = rng.sample(images, min(args.count, len(images)))
    args.output.mkdir(parents=True, exist_ok=True)

    for image_path in chosen:
        image = cv2.imread(str(image_path))
        if image is None:
            raise ValueError(f"Could not read image: {image_path}")
        height, width = image.shape[:2]
        label_path = label_dir / f"{image_path.stem}.txt"
        if label_path.exists():
            for line_number, row in enumerate(label_path.read_text().splitlines(), start=1):
                fields = row.split()
                if len(fields) != 5:
                    raise ValueError(f"Expected five YOLO columns at {label_path}:{line_number}")
                cls, cx, cy, bw, bh = map(float, fields)
                x1 = round((cx - bw / 2) * width)
                y1 = round((cy - bh / 2) * height)
                x2 = round((cx + bw / 2) * width)
                y2 = round((cy + bh / 2) * height)
                cv2.rectangle(image, (x1, y1), (x2, y2), (0, 220, 0), 2)
                cv2.putText(image, f"class {int(cls)}", (x1, max(18, y1 - 6)), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 220, 0), 2)
        else:
            raise FileNotFoundError(f"Missing label file (use empty files for good images): {label_path}")
        target = args.output / f"{image_path.stem}_review.jpg"
        if not cv2.imwrite(str(target), image):
            raise OSError(f"Could not write preview: {target}")
    print(f"Saved {len(chosen)} reviews to {args.output}. Check every box is tight and correctly placed.")

if __name__ == "__main__":
    main()
