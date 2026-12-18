#!/usr/bin/env python3
"""Evaluate a view-specific detector on its held-out test split and save metrics."""
from __future__ import annotations

import argparse
import json
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import yaml
from ultralytics import YOLO

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--view", choices=("body", "cap"), required=True)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--device", default="auto")
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--batch", type=int, default=16)
    parser.add_argument("--mode", choices=("defect", "material"), default="defect",
                        help="Defect presence gate or one labeled material per image")
    args = parser.parse_args()
    if not args.model.is_file():
        parser.error(f"Model checkpoint does not exist: {args.model}")
    if not args.data.is_file():
        parser.error(f"Dataset config does not exist: {args.data}")
    device = args.device
    if device == "auto":
        import torch
        device = "mps" if torch.backends.mps.is_available() else "0" if torch.cuda.is_available() else "cpu"
    output = args.output or ROOT / "examples" / f"{args.view}_evaluation.json"
    model = YOLO(str(args.model))
    dataset = yaml.safe_load(args.data.read_text())
    dataset_root = Path(dataset.get("path", args.data.parent))
    if not dataset_root.is_absolute():
        dataset_root = (args.data.resolve().parent / dataset_root).resolve()
    dataset["path"] = str(dataset_root)
    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as resolved_file:
        yaml.safe_dump(dataset, resolved_file, sort_keys=False)
        resolved_data_path = Path(resolved_file.name)
    validation_dir = Path(dataset["val"])
    if not validation_dir.is_absolute():
        validation_dir = dataset_root / validation_dir
    labels_dir = dataset_root / Path(dataset["val"]).parent / "labels"
    validation_images = sorted(p for p in validation_dir.iterdir() if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"})
    if not validation_images:
        parser.error(f"No validation images found at {validation_dir}")
    predictions = model.predict(source=[str(p) for p in validation_images], conf=0.001, imgsz=args.imgsz,
                                batch=args.batch, device=device, verbose=False, stream=True)
    candidates = {0.001, 0.999}
    validation_rows = []
    for image_path, prediction in zip(validation_images, predictions):
        label_path = labels_dir / f"{image_path.stem}.txt"
        if not label_path.exists():
            parser.error(f"Missing validation label file: {label_path}")
        label_lines = [line.split() for line in label_path.read_text().splitlines() if line.strip()]
        truth = bool(label_lines)
        truth_classes = {int(line[0]) for line in label_lines}
        confs = prediction.boxes.conf.cpu().tolist() if prediction.boxes is not None and len(prediction.boxes) else []
        class_ids = prediction.boxes.cls.cpu().tolist() if prediction.boxes is not None and len(prediction.boxes) else []
        candidates.update(float(c) for c in confs)
        validation_rows.append((truth, confs, class_ids, truth_classes))
    def image_f1(threshold: float) -> tuple[float, dict[str, int]]:
        tp = fp = fn = 0
        for truth, confs, _, _ in validation_rows:
            found = any(c >= threshold for c in confs)
            if truth and found: tp += 1
            elif truth: fn += 1
            elif found: fp += 1
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        return f1, {"tp": tp, "fp": fp, "fn": fn, "tn": len(validation_rows) - tp - fp - fn}
    positive_images = sum(truth for truth, _, _, _ in validation_rows)
    negative_images = len(validation_rows) - positive_images
    if args.mode == "material":
        class_ids = sorted({next(iter(classes)) for _, _, _, classes in validation_rows if len(classes) == 1})
        class_counts = {class_id: sum(classes == {class_id} for _, _, _, classes in validation_rows) for class_id in class_ids}
        all_material_labels_single = all(len(classes) == 1 for _, _, _, classes in validation_rows)
        deployment_ready = len(class_ids) >= 2 and all(count > 0 for count in class_counts.values()) and all_material_labels_single

        def material_score(threshold: float) -> tuple[float, dict[str, Any]]:
            tp = {class_id: 0 for class_id in class_ids}
            fp = {class_id: 0 for class_id in class_ids}
            fn = {class_id: 0 for class_id in class_ids}
            correct = 0
            for _, confs, predictions, classes in validation_rows:
                truth = next(iter(classes)) if len(classes) == 1 else None
                best_index = max(range(len(confs)), key=confs.__getitem__) if confs else None
                prediction = int(predictions[best_index]) if best_index is not None and confs[best_index] >= threshold else None
                if prediction == truth:
                    correct += 1
                for class_id in class_ids:
                    if prediction == class_id and truth == class_id: tp[class_id] += 1
                    elif prediction == class_id: fp[class_id] += 1
                    elif truth == class_id: fn[class_id] += 1
            f1s = []
            for class_id in class_ids:
                p = tp[class_id] / (tp[class_id] + fp[class_id]) if tp[class_id] + fp[class_id] else 0.0
                r = tp[class_id] / (tp[class_id] + fn[class_id]) if tp[class_id] + fn[class_id] else 0.0
                f1s.append(2 * p * r / (p + r) if p + r else 0.0)
            return (sum(f1s) / len(f1s) if f1s else 0.0,
                    {"accuracy": correct / len(validation_rows), "macro_f1": sum(f1s) / len(f1s) if f1s else 0.0,
                     "class_counts": {str(k): v for k, v in class_counts.items()}})

        if deployment_ready:
            scored = [(material_score(threshold)[0], threshold) for threshold in sorted(candidates)]
            best_f1 = max(score for score, _ in scored)
            threshold = max(value for score, value in scored if score == best_f1)
            validation_counts = material_score(threshold)[1]
        else:
            threshold, best_f1, validation_counts = None, None, None
    else:
        # A defect threshold cannot be tuned on defect-only images: it would hide false alarms.
        deployment_ready = positive_images > 0 and negative_images > 0
        if deployment_ready:
            scored = [(image_f1(threshold)[0], threshold) for threshold in sorted(candidates)]
            best_f1 = max(score for score, _ in scored)
            threshold = max(value for score, value in scored if score == best_f1)
            validation_counts = image_f1(threshold)[1]
        else:
            threshold, best_f1, validation_counts = None, None, None
    evaluation_confidence = threshold if threshold is not None else 0.25
    try:
        metrics = model.val(data=str(resolved_data_path), split="test", conf=evaluation_confidence, imgsz=args.imgsz,
                            batch=args.batch, device=device, plots=True, project=str(ROOT / "runs" / "detect" / "runs"),
                            name=f"{args.view}_inspection_test_v2")
    finally:
        resolved_data_path.unlink(missing_ok=True)
    result = {
        "inspection_view": args.view,
        "model": str(args.model.resolve()),
        "dataset_config": str(args.data.resolve()),
        "test_split": "test",
        "confidence_threshold": threshold,
        "deployment_ready": deployment_ready,
        "evaluation_mode": args.mode,
        "deployment_blockers": [] if deployment_ready else (["Material mode needs exactly one label per image and at least two represented classes in validation."] if args.mode == "material" else ["Validation split needs both clean (no-defect) and defective images to measure false alarms and tune a threshold."]),
        "threshold_source": ("maximum image-level macro F1 on validation set; tied thresholds prefer higher confidence" if args.mode == "material" else "maximum image-level F1 on validation set; tied thresholds prefer higher confidence") if deployment_ready else "Not tuned (metrics computed at 0.25 for reporting only)",
        "validation": {"split": "val", "images": len(validation_rows), "defect_images": positive_images, "clean_images": negative_images, "confidence_threshold": threshold, "image_level": ({**validation_counts, "f1": best_f1} if validation_counts is not None else None)},
        "evaluated_at_utc": datetime.now(timezone.utc).isoformat(),
        "metrics": {key: float(value) for key, value in metrics.results_dict.items()},
        "class_metrics": {
            str(name): {"map50_95": float(metrics.box.maps[i])}
            for i, name in (metrics.names.items() if isinstance(metrics.names, dict) else enumerate(metrics.names))
        },
        "limitation": "This result describes the supplied dataset and camera setup only; it is not factory validation.",
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))
    print(f"Saved held-out evaluation to {output}")


if __name__ == "__main__":
    main()
