#!/usr/bin/env python3
"""Select a confidence threshold on validation data, then evaluate once on held-out test."""
from __future__ import annotations
import argparse
import csv
import json
from pathlib import Path

import numpy as np
from ultralytics import YOLO

IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff"}


def images_for(root: Path, split: str):
    folder = root / "images" / split
    return sorted(p for p in folder.iterdir() if p.suffix.lower() in IMAGE_SUFFIXES)


def gt_boxes(label_path: Path, width: int, height: int):
    boxes = []
    if not label_path.exists():
        raise FileNotFoundError(f"Missing label file: {label_path}")
    for row in label_path.read_text().splitlines():
        if not row.strip():
            continue
        cls, cx, cy, bw, bh = map(float, row.split())
        boxes.append([ (cx-bw/2)*width, (cy-bh/2)*height, (cx+bw/2)*width, (cy+bh/2)*height ])
    return boxes


def iou(a, b):
    x1, y1 = max(a[0], b[0]), max(a[1], b[1])
    x2, y2 = min(a[2], b[2]), min(a[3], b[3])
    inter = max(0, x2-x1) * max(0, y2-y1)
    area_a = max(0, a[2]-a[0])*max(0, a[3]-a[1])
    area_b = max(0, b[2]-b[0])*max(0, b[3]-b[1])
    union = area_a + area_b - inter
    return inter / union if union else 0.0


def infer(model, dataset: Path, split: str):
    paths = images_for(dataset, split)
    predictions = model.predict(source=[str(p) for p in paths], conf=0.001, imgsz=640, device="cpu", verbose=False)
    rows = []
    for path, result in zip(paths, predictions):
        h, w = result.orig_shape
        gt = gt_boxes(dataset / "labels" / split / f"{path.stem}.txt", w, h)
        det = []
        if result.boxes is not None and len(result.boxes):
            coords = result.boxes.xyxy.cpu().numpy().tolist()
            confs = result.boxes.conf.cpu().numpy().tolist()
            det = [{"box": b, "conf": float(c)} for b, c in zip(coords, confs)]
        rows.append({"path": path, "gt": gt, "det": det})
    return rows


def image_metrics(rows, threshold):
    tp=fp=fn=tn=0
    for r in rows:
        truth = bool(r["gt"])
        found = any(d["conf"] >= threshold for d in r["det"])
        if truth and found: tp += 1
        elif truth: fn += 1
        elif found: fp += 1
        else: tn += 1
    precision=tp/(tp+fp) if tp+fp else 0.0
    recall=tp/(tp+fn) if tp+fn else 0.0
    f1=2*precision*recall/(precision+recall) if precision+recall else 0.0
    return {"tp":tp,"fp":fp,"fn":fn,"tn":tn,"precision":precision,"recall":recall,"f1":f1}


def box_metrics(rows, threshold, iou_threshold=0.5):
    tp=fp=fn=0
    for r in rows:
        preds=sorted((d for d in r["det"] if d["conf"]>=threshold),key=lambda d:d["conf"],reverse=True)
        used=set()
        for p in preds:
            choices=[(iou(p["box"],g),i) for i,g in enumerate(r["gt"]) if i not in used]
            best,idx=max(choices,default=(0.0,-1))
            if best>=iou_threshold:
                tp+=1; used.add(idx)
            else: fp+=1
        fn += len(r["gt"])-len(used)
    precision=tp/(tp+fp) if tp+fp else 0.0
    recall=tp/(tp+fn) if tp+fn else 0.0
    f1=2*precision*recall/(precision+recall) if precision+recall else 0.0
    return {"iou_threshold":iou_threshold,"tp":tp,"fp":fp,"fn":fn,"precision":precision,"recall":recall,"f1":f1}


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--model",type=Path,required=True)
    ap.add_argument("--dataset",type=Path,default=Path("data/yolo"))
    ap.add_argument("--output",type=Path,default=Path("examples/evaluation.json"))
    args=ap.parse_args()
    model=YOLO(str(args.model))
    val=infer(model,args.dataset,"val")
    candidates=sorted({0.001,0.999,*[d["conf"] for r in val for d in r["det"]]})
    scored=[(image_metrics(val,t)["f1"],t) for t in candidates]
    best_f1=max(s for s,_ in scored)
    threshold=max(t for s,t in scored if s==best_f1) # tie break toward fewer low-confidence alerts
    test=infer(model,args.dataset,"test")
    result={"model":str(args.model),"confidence_threshold":threshold,"threshold_selection":"maximum image-level F1 on validation set; tie broken toward higher confidence","validation":{"images":len(val),"image_level":image_metrics(val,threshold)},"test":{"images":len(test),"image_level":image_metrics(test,threshold),"box_level_iou_0_5":box_metrics(test,threshold,0.5)}}
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result,indent=2))
    print(f"Saved evaluation to {args.output}")

if __name__=="__main__": main()
