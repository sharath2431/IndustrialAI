# Whole-bottle inspection v2: data, training, and limits

## Bottle body

The local development copy is `data/body_surface/` and is ignored by Git. It is the **Plastic Shampoo Bottle Dataset for Surface Defects Detection**, by Fakhra Aftab and Majida Kazmi, Mendeley Data, DOI `10.17632/kthmmbsh8t.1`, licensed CC BY 4.0. Attribute the authors and license if sharing the dataset or derivatives.

It has 5,535 train, 1,582 validation, and 790 test images with ten box labels covering marginal/unacceptable label adhesion, dents, product-on-bottle, scuff, and label tear. It is limited to plastic shampoo bottles and its camera and defect mix may differ from the intended factory line. **All 7,907 images contain a defect label; there are no clean-bottle examples.** Training can teach the model to locate these labeled defects, but the available validation split cannot measure false alarms or safely tune the app's decision threshold.

The evaluator records box metrics on the held-out test split but sets `deployment_ready: false` when the validation split lacks either clean or defective examples. The app will not load a model with that report. Add representative clean and defective images from the target camera/product, split by capture session, then retrain/evaluate before enabling inspection.

```sh
.venv/bin/python scripts/train_inspection.py \
  --view body --data configs/inspection/body.yaml \
  --epochs 20 --imgsz 320 --batch 16 --device auto --skip-val

.venv/bin/python scripts/evaluate_inspection.py \
  --view body \
  --model runs/detect/runs/body_inspection_v2_full/weights/last.pt \
  --data configs/inspection/body.yaml --imgsz 320 --batch 16
```

The M1 backend was verified with PyTorch 2.6.0 and Apple MPS. MPS isn't visible inside the Codex sandbox, so training must run from the normal local environment/Terminal. A full-data 20-epoch M1 run was stopped during epoch 1 after the measured throughput implied many hours of compute; it produced no checkpoint. Check the printed run folder because Ultralytics adds a suffix if a name already exists.

## Bottle cap presence and material

`data/cap_presence_yolo/` is a converted public dataset of boxed multi-bottle packages. It has 5,420 train, 1,799 validation, and 920 test images, with `cap_present`, `cap_missing`, and `wrong_bottle`. The source is Mendeley Data `vk4hms8m6c`, license CC BY-NC 3.0. It is not a close-up cap inspection dataset and cannot teach plastic-vs-metal classification. Do not use it as evidence that a cap is present on a particular upright bottle or that it has a specific material.

The public **Metal Bottle caps** dataset from Technische Hochschule Köln lists `Metal Bottle Cap`, `Metal_bottle_cap`, `PET-Deckel`, and `Plastic Bottle Cap` labels among 21 total labels. It contains only 275 images (193 train, 66 validation, 16 test); its labels also cover litter/items and brand names. Roboflow states CC BY 4.0. The browser and direct download were blocked by Cloudflare in this environment, so no copy is in this repo. Even if acquired, 16 test images and the mixed litter domain are too small and mismatched to establish reliable factory performance.

For material classification, build a view-specific dataset using close-up images of attached caps, labeled `plastic_cap` or `metal_cap`, with both classes in all splits and complete photo sessions kept together. Include different cap colors, shapes, finishes, lighting, and the intended camera. Config scaffold: `configs/inspection/cap_material.yaml`. One blue plastic cap photo is not training data. Once data exists, use `scripts/train_inspection.py --view cap --data configs/inspection/cap_material.yaml ...`, then evaluate with `scripts/evaluate_inspection.py --view cap --mode material --model ... --data configs/inspection/cap_material.yaml`. Material evaluation requires exactly one material label per image and both materials represented in validation. The separate cap view stays disabled until the report passes the app startup gate.

## Current status

- Bottom: v1 detector remains installed; known `broken_small` misses remain.
- Body: training/evaluation pipeline is prepared, but no complete checkpoint exists. The available data has no clean controls, so it cannot yet be enabled as a production-like decision tool.
- Cap: a separate view is supported by the app architecture but there is no suitable local close-up cap defect/material dataset or evaluated checkpoint.
- Whole-bottle flow: the current screen analyzes one selected camera view per run. It does not combine bottom, body, and cap results from one full-bottle image.

## Sources

- [Mendeley shampoo-bottle surface dataset](https://data.mendeley.com/datasets/kthmmbsh8t/1)
- [Mendeley packaging dataset](https://data.mendeley.com/datasets/vk4hms8m6c/1)
- [Roboflow Metal Bottle caps dataset](https://universe.roboflow.com/technische-hochschule-kln-quxwe/metal-bottle-caps)
