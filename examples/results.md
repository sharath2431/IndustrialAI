# Stage 1 results log

## Final student demo: bottle_v1

- Dataset: MVTec AD bottle, obtained through the official MVTec download page; CC BY-NC-SA 4.0
- Fixed split seed: 42
- Split sizes: 176 train, 58 validation, 58 test; test contains 12 defective and 46 good images
- Model: Ultralytics YOLO26n (`yolo26n.pt`), Ultralytics 8.4.244
- Environment: Python 3.11.9, PyTorch 2.5.1, OpenCV 4.14.0.94, scikit-learn 1.9.1
- Training: 20 epochs, image size 640, batch 4, CPU on Apple M1
- Validation detector metrics at final epoch: precision 0.449, recall 0.381, mAP50 0.352, mAP50-95 0.156
- Confidence cutoff: 0.1583, selected on validation by maximum image-level F1; exact selection is automated in `scripts/evaluate.py`
- Validation image-level metrics at cutoff: 11/12 defects flagged, 1 missed, 0/46 good images flagged (F1 0.957)
- Held-out test image-level metrics at the validation cutoff: 9/12 defects flagged, 3 missed, 0/46 good images flagged (precision 1.000, recall 0.750, F1 0.857)
- Held-out test box-level metrics, one-to-one match at IoU >= 0.50: TP 6, FP 10, FN 6 (precision 0.375, recall 0.500, F1 0.429)
- Interpretation: the demo distinguishes most defective images at this operating point, but box localization is weak and some boxes are broad. It is not production-ready. Every alert needs human review.

## Repeatable demo

```bash
.venv/bin/python scripts/demo.py data/yolo/images/test/test__broken_large__004.png --confidence 0.1583
```

The annotated image is saved under `runs/detect/runs/demo/`. Try a different sample image path to inspect other examples. `runs/` is intentionally excluded from Git along with the model weights.

## Smoke run

- `bottle_smoke`: 2 epochs to confirm the pipeline runs; not a final model or reliable evaluation.

## Artifacts

- Best checkpoint: `runs/detect/runs/bottle_v1/weights/best.pt`
- Training and validation plots: `runs/detect/runs/bottle_v1/`
- Held-out test predictions at the selected threshold: `runs/detect/runs/bottle_test_final/`
- Machine-readable validation threshold and held-out test summary: `examples/evaluation.json`
- Label preview samples: `examples/label_review/` (ignored by Git)

Threshold was selected using validation only, then frozen before held-out test evaluation. Do not tune against the test set. MVTec AD must remain out of GitHub and cannot be used commercially under its license.
