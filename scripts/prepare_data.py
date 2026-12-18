#!/usr/bin/env python3
"""Convert MVTec AD bottle masks to YOLO boxes and make fixed stratified splits."""
from __future__ import annotations
import argparse
import csv
import random
import shutil
from pathlib import Path

import cv2

IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff"}


def collect(root: Path):
    product = root / "bottle"
    if not product.is_dir():
        raise FileNotFoundError(f"Expected MVTec product directory: {product}")
    samples = []
    for image in sorted((product / "train" / "good").glob("*")):
        if image.suffix.lower() in IMAGE_SUFFIXES:
            samples.append((image, None, "good"))
    test = product / "test"
    for defect_dir in sorted(p for p in test.iterdir() if p.is_dir() and p.name != "good"):
        mask_dir = product / "ground_truth" / defect_dir.name
        for image in sorted(p for p in defect_dir.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_SUFFIXES):
            mask = mask_dir / f"{image.stem}_mask.png"
            if not mask.is_file():
                raise FileNotFoundError(f"Missing mask for defective image {image}: expected {mask}")
            samples.append((image, mask, defect_dir.name))
    for image in sorted((test / "good").glob("*")):
        if image.suffix.lower() in IMAGE_SUFFIXES:
            samples.append((image, None, "good"))
    if not samples:
        raise ValueError(f"No bottle images found under {product}")
    return samples


def boxes_from_mask(mask_path: Path):
    mask = cv2.imread(str(mask_path), cv2.IMREAD_GRAYSCALE)
    if mask is None:
        raise ValueError(f"Could not read mask: {mask_path}")
    height, width = mask.shape
    binary = (mask > 0).astype("uint8")
    count, _, stats, _ = cv2.connectedComponentsWithStats(binary, connectivity=8)
    boxes = []
    for x, y, w, h, area in stats[1:count]:
        if area <= 0:
            continue
        boxes.append((0, (x + w / 2) / width, (y + h / 2) / height, w / width, h / height))
    return boxes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mvtec-root", required=True, type=Path, help="Extracted MVTec AD root containing bottle/")
    parser.add_argument("--output", type=Path, default=Path("data/yolo"))
    parser.add_argument("--splits-dir", type=Path, default=Path("splits"))
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    samples = collect(args.mvtec_root)
    # Split each source image exactly once, stratifying by defect category when counts permit.
    rng = random.Random(args.seed)
    grouped = {}
    for item in samples:
        grouped.setdefault(item[2], []).append(item)
    split_items = {"train": [], "val": [], "test": []}
    for category, items in sorted(grouped.items()):
        rng.shuffle(items)
        n = len(items)
        n_test = max(1, round(n * 0.2)) if n >= 3 else (1 if n == 2 else 0)
        n_val = max(1, round(n * 0.2)) if n >= 4 else (1 if n == 3 else 0)
        if n_test + n_val >= n and n >= 3:
            n_test, n_val = 1, 1
        split_items["test"].extend(items[:n_test])
        split_items["val"].extend(items[n_test:n_test + n_val])
        split_items["train"].extend(items[n_test + n_val:])

    if args.output.exists():
        shutil.rmtree(args.output)
    for split in split_items:
        (args.output / "images" / split).mkdir(parents=True, exist_ok=True)
        (args.output / "labels" / split).mkdir(parents=True, exist_ok=True)
    args.splits_dir.mkdir(parents=True, exist_ok=True)

    for split, items in split_items.items():
        manifest = []
        for image, mask, category in sorted(items, key=lambda x: str(x[0])):
            # Include source category and original folder in the name to avoid collisions.
            rel = image.relative_to(args.mvtec_root / "bottle")
            stem = "__".join(rel.with_suffix("").parts)
            target_image = args.output / "images" / split / f"{stem}{image.suffix.lower()}"
            target_label = args.output / "labels" / split / f"{stem}.txt"
            shutil.copy2(image, target_image)
            boxes = boxes_from_mask(mask) if mask else []
            target_label.write_text("".join(" ".join([str(c), f"{cx:.6f}", f"{cy:.6f}", f"{w:.6f}", f"{h:.6f}"]) + "\n" for c, cx, cy, w, h in boxes))
            manifest.append({"split": split, "image_id": str(rel), "category": category, "is_good": str(mask is None).lower()})
        with (args.splits_dir / f"{split}.csv").open("w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=["split", "image_id", "category", "is_good"])
            writer.writeheader()
            writer.writerows(manifest)
    counts = {split: len(items) for split, items in split_items.items()}
    print(f"Prepared {len(samples)} images at {args.output}; split counts: {counts}")
    print("Review label overlays before training. Splits are fixed by the seed and saved as CSV.")

if __name__ == "__main__":
    main()
