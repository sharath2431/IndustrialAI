#!/usr/bin/env python3
"""Convert the Mendeley cap/presence polygon labels to YOLO detection boxes."""
from __future__ import annotations

import argparse
import shutil
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SOURCE_NAME = "Dataset of Packaging"
SPLITS = ("train", "valid", "test")
CLASS_REMAP = {0: 0, 1: 1, 2: 2}  # discard the background box class


def polygon_to_box(values: list[float]) -> tuple[float, float, float, float]:
    xs, ys = values[0::2], values[1::2]
    if len(xs) < 3 or len(xs) != len(ys):
        raise ValueError("a polygon must have at least three x/y points")
    x1, x2 = max(0.0, min(xs)), min(1.0, max(xs))
    y1, y2 = max(0.0, min(ys)), min(1.0, max(ys))
    if x2 <= x1 or y2 <= y1:
        raise ValueError("polygon produced an empty bounding box")
    return (x1 + x2) / 2, (y1 + y2) / 2, x2 - x1, y2 - y1


def convert(source: Path, destination: Path) -> None:
    counts = {split: {"images": 0, "boxes": 0, "missing_cap": 0} for split in SPLITS}
    for split in SPLITS:
        image_dir = source / split / "images"
        label_dir = source / split / "labels"
        if not image_dir.is_dir() or not label_dir.is_dir():
            raise FileNotFoundError(f"Expected images and labels under {source / split}")
        out_images, out_labels = destination / split / "images", destination / split / "labels"
        out_images.mkdir(parents=True, exist_ok=True)
        out_labels.mkdir(parents=True, exist_ok=True)
        for image in sorted(p for p in image_dir.iterdir() if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}):
            label = label_dir / f"{image.stem}.txt"
            if not label.is_file():
                raise FileNotFoundError(f"Image has no source annotation: {image}")
            with Image.open(image) as opened:
                opened.verify()
            rows = []
            for line_number, raw in enumerate(label.read_text().splitlines(), 1):
                if not raw.strip():
                    continue
                fields = raw.split()
                original_class = int(fields[0])
                if original_class not in CLASS_REMAP:
                    continue
                coords = [float(value) for value in fields[1:]]
                if len(coords) < 6 or len(coords) % 2:
                    raise ValueError(f"Malformed polygon in {label}:{line_number}")
                cx, cy, width, height = polygon_to_box(coords)
                rows.append(f"{CLASS_REMAP[original_class]} {cx:.8f} {cy:.8f} {width:.8f} {height:.8f}")
                counts[split]["boxes"] += 1
                if original_class == 1:
                    counts[split]["missing_cap"] += 1
            shutil.copy2(image, out_images / image.name)
            (out_labels / f"{image.stem}.txt").write_text("\n".join(rows) + ("\n" if rows else ""))
            counts[split]["images"] += 1
    print("Prepared cap-presence detection data:")
    for split, values in counts.items():
        print(f"  {split}: {values['images']} images, {values['boxes']} retained boxes, {values['missing_cap']} missing-cap boxes")
    print("Derived YOLO boxes from published polygons; class `box` was omitted.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=ROOT / "data" / "cap_presence" / SOURCE_NAME)
    parser.add_argument("--destination", type=Path, default=ROOT / "data" / "cap_presence_yolo")
    args = parser.parse_args()
    if args.destination.exists() and any(args.destination.iterdir()):
        parser.error(f"Destination already contains files: {args.destination}; remove it before rebuilding")
    convert(args.source.resolve(), args.destination.resolve())


if __name__ == "__main__":
    main()
