#!/usr/bin/env python3
"""Run the trained bottle detector on one image and save an annotated preview."""
from __future__ import annotations
import argparse
from pathlib import Path
from ultralytics import YOLO


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("image",type=Path)
    ap.add_argument("--model",type=Path,default=Path("runs/detect/runs/bottle_v1/weights/best.pt"))
    ap.add_argument("--confidence",type=float,default=0.38)
    ap.add_argument("--output",type=Path,default=Path("runs/detect/runs/demo"))
    args=ap.parse_args()
    if not args.image.is_file(): ap.error(f"Image not found: {args.image}")
    if not args.model.is_file(): ap.error(f"Model not found: {args.model}")
    model=YOLO(str(args.model))
    results=model.predict(source=str(args.image),conf=args.confidence,imgsz=640,device="cpu",save=True,project=str(args.output.parent),name=args.output.name,exist_ok=True,verbose=False)
    count=sum(len(r.boxes) for r in results)
    print(f"{count} defect box(es) predicted at confidence {args.confidence:.3f}.")
    print(f"Annotated demo saved to {args.output.resolve()}")

if __name__=="__main__": main()
