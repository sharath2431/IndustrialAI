#!/usr/bin/env python3
"""Score one sensor record with the AI4I demo model (not a calibrated field risk)."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import joblib

HERE=Path(__file__).resolve().parent
MODEL=HERE/"models"/"ai4i_random_forest.joblib"
METRICS=HERE/"results"/"baseline_metrics.json"
FEATURES=["Type","Air temperature [K]","Process temperature [K]","Rotational speed [rpm]","Torque [Nm]","Tool wear [min]"]


def prompt_record():
    print("Enter one machine reading (use the units shown). Type is L, M, or H.")
    machine_type=input("Product type [L/M/H]: ").strip().upper()
    while machine_type not in {"L","M","H"}:
        print("Please enter L, M, or H.")
        machine_type=input("Product type [L/M/H]: ").strip().upper()
    vals=[]
    prompts=[("Air temperature [K]: ",float),("Process temperature [K]: ",float),
             ("Rotational speed [rpm]: ",float),("Torque [Nm]: ",float),("Tool wear [min]: ",float)]
    for label,parser in prompts:
        while True:
            raw=input(label).strip()
            try:
                value=parser(raw)
                if value < 0: raise ValueError
                vals.append(value); break
            except ValueError:
                print("Enter a non-negative number.")
    return [machine_type,*vals]


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--type",choices=["L","M","H"],help="Product quality variant")
    ap.add_argument("--air-temperature",type=float)
    ap.add_argument("--process-temperature",type=float)
    ap.add_argument("--rotational-speed",type=float)
    ap.add_argument("--torque",type=float)
    ap.add_argument("--tool-wear",type=float)
    args=ap.parse_args()
    values=[args.type,args.air_temperature,args.process_temperature,args.rotational_speed,args.torque,args.tool_wear]
    if all(v is None for v in values):
        values=prompt_record()
    elif any(v is None for v in values):
        ap.error("Provide all six sensor fields, or provide none to use interactive prompts.")
    if any(v < 0 for v in values[1:]):
        ap.error("Sensor values must be non-negative.")
    if not MODEL.is_file() or not METRICS.is_file():
        ap.error("Model artifacts are missing. Run predictive_maintenance/train_baseline.py first.")
    model=joblib.load(MODEL)
    metrics=json.loads(METRICS.read_text())
    threshold=metrics["validation"]["threshold"]
    score=float(model.predict_proba([values])[0,1])
    label="FLAG FOR HUMAN REVIEW" if score>=threshold else "Below demo alert threshold"
    record=dict(zip(FEATURES,values))
    print("\nAI4I 2020 synthetic-data baseline")
    print(f"Model score: {score:.1%} (not calibrated as a real-world failure probability)")
    print(f"Validation-selected threshold: {threshold:.3f}")
    print(f"Result: {label}")
    print("This prototype does not estimate time-to-failure. A person must assess any alert; do not use it to control equipment.")
    print("Input record: "+json.dumps(record))

if __name__=="__main__": main()
