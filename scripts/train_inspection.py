#!/usr/bin/env python3
"""Train a dedicated IndustrialAI inspection model for one camera view."""
from __future__ import annotations

import argparse
import tempfile
from pathlib import Path

import yaml
from ultralytics import YOLO

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--view", choices=("body", "cap"), required=True)
    parser.add_argument("--data", type=Path, required=True, help="YOLO data YAML for this view")
    parser.add_argument("--model", default="yolo26n.pt", help="Pretrained Ultralytics checkpoint")
    parser.add_argument("--epochs", type=int, default=50)
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--batch", type=int, default=4)
    parser.add_argument("--device", default="auto", help="auto, cpu, mps, or a CUDA device index")
    parser.add_argument("--fraction", type=float, default=1.0, help="Use 1.0 for a complete training run")
    parser.add_argument("--name", help="Optional output run name")
    parser.add_argument("--no-amp", action="store_true", help="Disable mixed precision if the selected device has an AMP issue")
    parser.add_argument("--skip-val", action="store_true", help="Skip slow per-epoch validation; run held-out evaluation separately")
    args = parser.parse_args()
    if not args.data.is_file():
        parser.error(f"Dataset config does not exist: {args.data}")
    if args.epochs < 1 or args.imgsz < 320 or args.batch < 1 or not 0 < args.fraction <= 1:
        parser.error("epochs, image size, batch, and fraction must be positive and valid")

    device = args.device
    if device == "auto":
        import torch
        device = "mps" if torch.backends.mps.is_available() else "0" if torch.cuda.is_available() else "cpu"

    run_name = args.name or f"{args.view}_inspection_v2"
    dataset = yaml.safe_load(args.data.read_text())
    dataset_root = Path(dataset.get("path", "."))
    if not dataset_root.is_absolute():
        dataset_root = (args.data.resolve().parent / dataset_root).resolve()
    dataset["path"] = str(dataset_root)
    with tempfile.NamedTemporaryFile(mode="w", suffix=".yaml", delete=False) as resolved_file:
        yaml.safe_dump(dataset, resolved_file, sort_keys=False)
        resolved_data_path = Path(resolved_file.name)
    model = YOLO(args.model)
    try:
        model.train(
            data=str(resolved_data_path),
            epochs=args.epochs,
            imgsz=args.imgsz,
            batch=args.batch,
            device=device,
            workers=2,
            seed=42,
            deterministic=True,
            project=str(ROOT / "runs" / "detect" / "runs"),
            name=run_name,
            exist_ok=False,
            fraction=args.fraction,
            amp=not args.no_amp,
            plots=True,
            val=not args.skip_val,
        )
    finally:
        resolved_data_path.unlink(missing_ok=True)
    print(f"Candidate checkpoint: {ROOT / 'runs' / 'detect' / 'runs' / run_name / 'weights' / 'best.pt'}")
    print("Do not configure the app to use this model until held-out evaluation and camera-view review pass.")


if __name__ == "__main__":
    main()
