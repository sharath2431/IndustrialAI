# IndustrialAI: Bottle Defect Detector

IndustrialAI is being built in focused modules. Part 1 is a bottle defect-detection student demo; Part 2 is an offline predictive-maintenance baseline using AI4I 2020. Both are prototypes, not production systems.

- [Part 1: AI quality inspection](examples/results.md)
- [Part 2: Predictive maintenance](predictive_maintenance/README.md) — chronological AI4I failure model, held-out evaluation and interactive command-line scorer

## Part 1 — AI Quality Inspection

A repeatable student demo that trains an object detector to box visible defects in bottle photos. It includes good bottles so false alarms can be measured. It is not a production inspection system.

## Scope

- MVTec AD bottle category only
- Convert ground-truth pixel masks to YOLO detection boxes
- Fixed, seeded train/validation/test image splits
- Train a small Ultralytics YOLO baseline and predict on the held-out test images
- Record false alarms on good bottles, missed defects and box quality

## Data and licence

Download MVTec AD from its official source and follow its CC BY-NC-SA 4.0 terms. Credit MVTec. Do not commit the dataset to GitHub or use it for a commercial pilot. Check the dataset and model licences before publishing weights or images. A results table and your own labelled diagram are safer README visuals.

Expected extracted structure: `mvtec_anomaly_detection/bottle/{train/good,test/good,test/<defect>,ground_truth/<defect>}`.

## Local setup (Apple Silicon Mac)

Use Python 3.11 (recommended) and VS Code. This project uses a virtual environment so packages stay inside the project. Training on an M1 with 8 GB memory is suitable for a small baseline, but will be slower than a supported GPU runtime; close memory-heavy apps and begin with 2 epochs. PyTorch's MPS support can vary by package/model, so the first run can use CPU for reliability.

```bash
cd /path/to/industrialai-stage1
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python --version
```

If `python3.11` is unavailable, install Python 3.11 from python.org or Homebrew, then reopen Terminal. The system Python 3.9 is too old for this recommended environment.

## Prepare data

Keep the original archive outside the repo. After extraction, run from the project directory:

```bash
python scripts/prepare_data.py --mvtec-root /path/to/mvtec_anomaly_detection --seed 42
```

This creates `data/yolo/` and CSV manifests in `splits/`. Each original image is assigned to one split. Label files are written for good images as empty files. Generate a reproducible visual audit before training:

```bash
python scripts/preview_labels.py --split train --count 10
```

Open the saved files in `examples/label_review/` and confirm each box is tight and correctly placed. Repeat with `--split val` and `--split test` if useful.

Edit `data.yaml` and replace its placeholder with the full path to this project's `data/yolo` directory.

## Train and predict

First catch setup problems with a short run:

```bash
yolo detect train model=yolo26n.pt data=data.yaml epochs=2 imgsz=640 batch=4 device=cpu project=runs name=bottle_smoke seed=42
```

Then use a fresh run name for the baseline (M1 CPU may take a while):

```bash
yolo detect train model=yolo26n.pt data=data.yaml epochs=20 imgsz=640 batch=4 device=cpu project=runs name=bottle_v1 seed=42
yolo detect predict model=runs/bottle_v1/weights/best.pt source=data/yolo/images/test conf=0.25 save=True project=runs name=bottle_test_v1
```

If your installed Ultralytics version does not recognize `yolo26n.pt`, use a supported small detection checkpoint documented by the installed version and record its exact name and package version in the results. Do not silently compare it with another model.

## Evaluation and honest reporting

Choose the confidence threshold using validation data only, then freeze it before evaluating the test set. Object detection mAP alone does not tell the whole story. Record test counts, defective images flagged/missed, good images falsely flagged, and whether predicted boxes cover the visible defect. Save a few successes and failures, subject to licence limits. Never tune against the test set.

| Model/run | Threshold | Test good | Good false alarms | Test defective | Defects missed | Notes on box quality |
|---|---:|---:|---:|---:|---:|---|
| TBD | TBD | TBD | TBD | TBD | TBD | TBD |

A human inspector must review alerts. This demo is not validated for factory use and must not control a production line.

## Project layout

```text
scripts/prepare_data.py   mask conversion and reproducible split preparation
scripts/preview_labels.py visual audit of converted bounding boxes
scripts/evaluate.py      select threshold on validation; evaluate held-out test
scripts/demo.py          save annotated predictions for one image
splits/                   image IDs and categories for each split (no images)
data.yaml                 YOLO dataset configuration
data/                     generated dataset; ignored by Git
runs/                     generated training runs; ignored by Git
examples/                 results and approved demo materials
```

## Current baseline results

The 20-epoch CPU baseline completed on the bottle split. `scripts/evaluate.py` chooses the confidence threshold by maximum image-level F1 on validation, then evaluates the frozen threshold on the held-out test split. The selected threshold was 0.1583. Test image-level results: 9/12 defective images flagged, 3 missed, and 0/46 good images falsely flagged. At box IoU >= 0.50, test precision was 0.375 and recall was 0.500, so localization remains weak. **Known v1 limitation:** during the Stage 7 browser check, `test__broken_small__009.png` (labeled as a broken-small defect) returned “No defect detected.” Review this miss, related failures, and small-defect coverage as a v2 starting point. The app is a local portfolio demo: it is not publicly deployed or ready for factory use. Inspectors must review every alert. Full metrics and limitations are in [`examples/results.md`](examples/results.md).

## Run the demo on one image

```bash
.venv/bin/python scripts/demo.py data/yolo/images/test/test__broken_large__004.png --confidence 0.1583
```

The annotated image is saved under `runs/detect/runs/demo/`.

## Next stages

Stages 2 and 3 added the bottle detector and AI4I 2020 maintenance baseline. Stage 4 connects both models to a local web app with human review history. Stage 5 adds manually entered shift records and production analytics. Stage 6 adds an evidence-based consulting flow. Stage 7 local build and browser acceptance checks have passed; this validates a local prototype deployment, not production readiness.

The Stage 1 planning brief targets a bottle/packaging SME as a **user-selected research hypothesis**, not a validated customer segment. See [`docs/phase1-research-plan.md`](docs/phase1-research-plan.md) for user roles, interview questions, assumptions, and exit criteria. No customer interviews have been completed or represented as research findings.

## Stage 4 — Local full-stack review app

This stage runs the existing Stage 2 YOLO bottle detector and Stage 3 AI4I random-forest model through a local FastAPI service, saves each prediction in PostgreSQL, and provides React screens for quality inspection, maintenance screening, and review history. The detector threshold remains `0.15831078588962555`; the maintenance threshold remains the validation-selected `0.42853530125009315`. The app labels outputs as predictions that need human review. They are not confirmed defects, failures, or real-world failure probabilities.

### Requirements and model files

- Python 3.11 and the existing project `.venv`, with packages from both `requirements.txt` and `stage4_app/backend/requirements.txt`.
- PostgreSQL 17 or 18. On macOS, install [Postgres.app](https://postgresapp.com/) in `/Applications`, or keep the local ignored copy under `stage4_app/tools/Postgres.app`.
- Node.js 20.19+ or 22.12+ and pnpm 10+. Install Node from [nodejs.org](https://nodejs.org/) if needed, then enable pnpm with `corepack enable`. `stage4_app/frontend/package.json` and `pnpm-lock.yaml` pin the app dependencies; install them with `pnpm install --frozen-lockfile`.
- Keep the trained model files in their existing locations:
  - Bottle model: `runs/detect/runs/bottle_v1/weights/best.pt`
  - Maintenance model: `predictive_maintenance/models/ai4i_random_forest.joblib`
  - Saved thresholds: `examples/evaluation.json` and `predictive_maintenance/results/baseline_metrics.json`

The two trained model files are **not included in Git**. A clean checkout needs them before the API can start: create the bottle detector by following the licensed MVTec preparation/training steps above, and create the maintenance model with `.venv/bin/python predictive_maintenance/train_baseline.py` after obtaining the AI4I CSV described in [`predictive_maintenance/README.md`](predictive_maintenance/README.md). The MVTec images, AI4I CSV, YOLO base checkpoint, trained `.pt`/`.joblib` weights, local uploads, and database files are excluded from Git. The repository includes metrics, code, the synthetic production sample CSV, and manual test evidence only. Do not redistribute MVTec images or weights unless their license permits it; the walkthrough's bottle test image comes from MVTec AD (CC BY-NC-SA 4.0).

The API also accepts `BOTTLE_MODEL_PATH`, `MAINTENANCE_MODEL_PATH`, `DATABASE_URL`, and `UPLOAD_DIR` environment overrides. Do not put database passwords, API keys, or other secrets in Git. Dataset files, trained weights, uploads, local PostgreSQL data, and the local Postgres.app copy are ignored by Git.

#### Bottle-bottom, body, and cap scope

The installed Stage 2 detector is a **bottle-bottom-only** model. It does not inspect the side wall or the cap. The Quality Inspection screen makes the camera view explicit and supports separate bottom, body, and cap model slots; body and cap stay unavailable until their own weights and matching held-out evaluation reports are installed. The app must not treat one view's prediction as another view's result. Each run analyzes one selected camera view; the app does not combine all views into a single full-bottle result.

The body training data, attribution, M1 training workflow, evaluation gate, and current limits are documented in [`docs/inspection-v2-data.md`](docs/inspection-v2-data.md). The available body dataset has no clean-bottle examples, so its decision threshold cannot be safely evaluated and the body model stays disabled. Cap material classification is also **not complete**: the available public dataset is very small and mismatched to factory photos, and its download was blocked. A cap model trained on close-up attached-cap photos labeled plastic or metal is still needed. Do not describe the current app as detecting the whole bottle until matching body and cap models have passed held-out evaluation on representative camera images.

### Start locally on macOS

Open three VS Code terminal tabs from the project root (`industrialai-stage1`). The first script initializes a local database the first time and starts PostgreSQL on `127.0.0.1:5432`:

```bash
bash stage4_app/scripts/start_postgres.sh
```

In the second terminal, start FastAPI. It loads the saved models and creates the history table on startup:

```bash
source .venv/bin/activate
python -m pip install -r requirements.txt -r stage4_app/backend/requirements.txt
uvicorn app.main:app --app-dir stage4_app/backend --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000/docs` to inspect and manually try the API endpoints. FastAPI creates the prediction-history and production-record tables on startup. In the third terminal, install the JavaScript packages once and start React:

```bash
cd stage4_app/frontend
pnpm install --frozen-lockfile
pnpm dev --host 127.0.0.1
```

Open `http://127.0.0.1:5173`. Vite forwards the local API and image requests to FastAPI. Stop the Python and React processes with Control+C. Stop PostgreSQL when it is no longer needed:

```bash
bash stage4_app/scripts/stop_postgres.sh
```

### Screens and saved review flow

- **Quality inspection:** upload JPG, PNG, or WebP up to 12 MB. The saved YOLO model returns defect boxes and confidence; the screen draws the boxes over the uploaded image.
- **Predictive maintenance:** enter product type (`L`, `M`, or `H`), air and process temperatures in K, rotational speed in rpm, torque in Nm, and tool wear in minutes. The exact Stage 3 feature order and validation threshold are reused.
- **Review history:** list both kinds of predictions, filter by model, see saved input and outcome, and mark a pending run as reviewed. Uploaded bottle images remain available through their prediction history record.

Every accepted prediction stores its timestamp, inputs or image reference, model result, and pending review status in PostgreSQL. Rejected files and incomplete sensor forms are not stored. Marking a result reviewed only records that a person checked it; the app does not record whether the person confirmed a defect or failure.

### Stage 4 verification record

The saved good bottle `data/yolo/images/test/test__good__000.png` returned **No defect detected** in FastAPI `/docs`. The known broken bottle `data/yolo/images/test/test__broken_large__004.png` returned a possible defect at **38.3% confidence** with a bounding box, using the existing 0.1583 threshold. Two sensor examples returned opposite outputs using the existing 0.4285 threshold: `M, 300.8 K, 312.0 K, 1274 rpm, 67.3 Nm, 159 min` scored **0.5582** and was flagged; `M, 300.8 K, 312.0 K, 1443 rpm, 53.3 Nm, 151 min` scored **0.0636** and was below threshold. Both matched the saved offline model.

Browser verification is complete. Both bottle examples and both opposite sensor examples matched their saved offline model outputs. A non-image upload showed an error and added no history row; an empty sensor form listed missing readings and added no row. The defective bottle run was marked reviewed, then FastAPI was restarted; it still appeared as reviewed from PostgreSQL afterward. This local app is not a production-qualified safety system.

## Stage 5 — Business intelligence (initial slice)

The local dashboard now has a **Business intelligence** screen for manually entered shift results. It captures production date, line/machine, shift, product/SKU, planned production minutes (excluding planned breaks), unplanned downtime and its reason, total and rejected units, and ideal cycle seconds per unit. The API stores these in a new `production_records` table without changing existing prediction history. Duplicate line/date/shift/product entries are rejected. The reporting period defaults to the latest 30 days and can be changed in the screen.

The screen summarizes output, rejects, downtime by reason, availability, performance, quality, and OEE, with daily trends, line/product comparisons, descriptive highlights, recent shift records, and CSV export. The API endpoints are `POST /api/production/records`, `GET /api/production/records`, `GET /api/analytics/production`, and `GET /api/analytics/production/export.csv`. OEE uses `availability × performance × quality`; the metric definitions are returned by the analytics endpoint. Performance above 100% is shown and flagged as a likely cycle-time or data-entry issue instead of silently capped. CSV text fields are escaped to reduce spreadsheet formula injection risk.

A **Load sample data** button imports 84 invented shifts from `stage4_app/sample_data/production_shifts.csv`; these are synthetic demo data, not records from a real factory. The sample is visibly marked and filterable separately from manually entered records. The default report excludes sample rows. The API import endpoint is `POST /api/production/sample-data` and is idempotent. Manually entered values are operator-provided and are not independently verified or automatically collected from factory equipment. Keep synthetic demo data separate from real factory records and do not use demo values for operational decisions. This remains a local prototype without machine/ERP integration or user authentication.

This is a local Stage 5 prototype, not a connected factory data pipeline. Real shift values must be entered manually and reports only describe the selected records. AI inspection alerts are model predictions, not confirmed defects, and are not counted as production rejects. ERP/MES imports, customer-validated metric definitions, role-specific access, and broader BI work remain. The local app should stay bound to loopback; authentication and deployment hardening belong to Stage 7.

## Stage 6 — Digital advisor (first end-to-end slice)

The **Digital advisor** uses a date, source, line, and product scope to read the same saved Stage 5 production records and backend OEE metrics. `GET /api/advisor/assessment` returns that source snapshot, an explainable rule result, and a four-area SME assessment. The first rule treats an `Equipment fault` entry as an event to verify against stop timestamps, operator notes, and work orders; a single shift is never described as a trend or diagnosis. Empty scopes show “Not enough data for a recommendation” and clear the previous result. Missing downtime reasons ask for better logging. Synthetic samples and the known 18 Dec 2026 Stage 5 test fixture carry a visible **Demo data** label.

The page includes an editable ROI scenario calculator backed by `POST /api/advisor/roi`. Recovered minutes are bounded by the largest matching per-shift Equipment fault loss; empty, invalid, and above-limit assumptions are rejected rather than changed to zero or silently capped. The low/base/high example defaults to 2/5/8 minutes per shift, 40 comparable shifts per month, €120 per recovered hour, €1,000 one-time cost, and €50 monthly running cost. These figures are assumptions, not measured savings. The calculator shows gross and net monthly benefit, payback, and simple first-year ROI (320% for the €350/month base case).

The printable in-app consulting report uses the same filtered evidence and calculator output. It includes ranked actions, a process-gap assessment, owners, follow-up KPIs, limitations, and a verify-first pilot plan. The test notes and sample report are in [`docs/evidence/stage6-browser-check.md`](docs/evidence/stage6-browser-check.md) and [`docs/evidence/stage6-consulting-report.md`](docs/evidence/stage6-consulting-report.md). The recommendation must not be used to diagnose a fault or authorize maintenance work; onsite checks and factory approval are required before any pilot.

For isolated Stage 6 browser work, `stage4_app/frontend/vite.stage6.config.ts` serves the UI on `127.0.0.1:5175` and proxies to the backend on port `8002`. Start FastAPI with `DATABASE_URL` pointed at a dedicated local test database so the Stage 5 database stays separate.

## Stage 7 — Final checks and local deployment (local acceptance passed)

Stage 7 begins with a localhost-only Docker Compose deployment and disposable cross-stage regression checks. Compose binds the web/API ports to loopback, uses a named PostgreSQL volume, and requires model files already present locally; model weights are excluded from the build context and Git. The app creates or compatibly updates its schema at startup. This prototype does not yet include authenticated users, TLS, backups, or production hosting configuration. Never reuse a production database or credentials for this local stack.

To run from a clean checkout, first provide these local files at the paths configured in `.env.example`:

- `runs/detect/runs/bottle_v1/weights/best.pt` — trained bottle detector. Follow the MVTec setup and YOLO training instructions earlier in this README; obtain the data and checkpoint from their permitted sources.
- `predictive_maintenance/models/ai4i_random_forest.joblib` — generated with `.venv/bin/python predictive_maintenance/train_baseline.py` after obtaining the AI4I CSV. See the linked dataset and training notes above.

Then copy `.env.example` to `.env`, replace `POSTGRES_PASSWORD` with a new 64-character hexadecimal secret, and adjust both model paths if your files are elsewhere. The app will not start without these files. Build and start the isolated local stack with:

```sh
docker compose config
docker compose up --build -d
docker compose ps
```

Open the UI at `http://127.0.0.1:18080`; API health is available at `http://127.0.0.1:18000/health`. These loopback ports avoid colliding with the Stage 4/6 development services. To stop it, use `docker compose down`; `docker compose down -v` also deletes its dedicated Compose database and upload volumes.

The cross-stage regression suite uses an in-memory SQLite database and deterministic model stubs, so it does not connect to PostgreSQL, alter saved production data, or retrain models:

```sh
.venv/bin/python -m unittest discover -s tests -v
```

The local Compose build, fresh-database startup, model loading, API health, manual shift checks, and browser smoke checks passed on 2026-12-18. See [`docs/evidence/stage7-check.md`](docs/evidence/stage7-check.md). This completes the local prototype acceptance slice; authenticated access, TLS, backups, monitoring, and production hosting still need separate design and verification before any real factory deployment.
