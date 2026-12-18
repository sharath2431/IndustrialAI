# IndustrialAI — project handoff

This document is for continuing the project in another ChatGPT account or with another developer. It records the project intent, implemented work, current files, setup, results, limitations, and the planned next phases. Read this together with `README.md` and the linked module READMEs.

## 1. Project goal

Build **IndustrialAI**, a manufacturing-focused AI dashboard initially aimed at small and medium-sized manufacturers. The long-term concept has four product modules:

1. **AI Quality Inspection:** use camera images to find visible product defects.
2. **Predictive Maintenance:** screen sensor readings for possible machine-failure signals.
3. **Production Analytics:** show production, defects, and machine downtime; later this may include OEE.
4. **AI Business Advisor / Digital Consulting:** draft recommendations, transformation assessments, ROI calculations, and implementation reports for human review.

The proposed long-term stack is React + TypeScript, Python + FastAPI, YOLO, scikit-learn/PyTorch, PostgreSQL, Recharts, an LLM API, Docker, and GitHub. Only the parts needed for the current model prototypes and local review app have been built. Recharts, LLM integrations, Docker deployment, OEE, consulting/ROI, and cloud deployment remain future work.

## 2. Roadmap and status

The user's roadmap has seven phases. Work so far has established the first two AI modules and connected them in a local app:

| Phase | Goal | Status |
|---|---|---|
| 1 — Research and planning | Define the manufacturing problem, customers, requirements, architecture | Bottle/packaging SME hypothesis and interview/requirements plan documented in `docs/phase1-research-plan.md`; no customer interviews or validation findings yet. |
| 2 — AI Quality Inspection | Train and evaluate an initial bottle defect detector | Implemented as a student prototype; details below. |
| 3 — Predictive Maintenance | Build a machine-failure model from AI4I 2020 | Implemented as an offline model and reused in the web app. |
| 4 — Full-stack application | Connect both models to FastAPI/PostgreSQL and React | Implemented and manually verified locally. |
| 5 — Business Intelligence | Production analytics, recommendations, reporting, OEE | In progress: manual shift entry, production summaries, daily trends, and OEE calculations added; external data integrations and broader reporting remain. |
| 6 — Digital Consulting | SME transformation assessment, ROI, implementation report | Not started. |
| 7 — Testing and deployment | Broader testing, Docker, deployment, documentation | Not started. |

**Naming note:** the folder is still named `industrialai-stage1` because that was the original workspace name. It now contains work for the bottle model, the maintenance model, and the Phase 4 local app. The folder name does not mean only Phase 1 is complete.

## 3. Workspace and important files

Current project folder on the original Mac:

`/Users/sharath/Documents/Codex/2026-12-17/ca/outputs/industrialai-stage1`

Open that folder in VS Code. Key files:

```text
README.md                                  Main project and local setup guide
PROJECT_HANDOFF.md                         This transfer document
docs/phase1-research-plan.md                Bottle/packaging SME hypothesis and customer interview plan
scripts/prepare_data.py                     MVTec-to-YOLO preparation and fixed splits
scripts/preview_labels.py                   Visual label review helper
scripts/evaluate.py                         Validation threshold and held-out evaluation
scripts/demo.py                             One-image bottle demo
examples/results.md                         Bottle detector evaluation notes
examples/evaluation.json                    Bottle threshold and metrics
predictive_maintenance/README.md             AI4I model explanation and metrics
predictive_maintenance/train_baseline.py     Offline maintenance training pipeline
predictive_maintenance/predict_record.py     Offline maintenance scorer
predictive_maintenance/results/baseline_metrics.json
stage4_app/backend/app/main.py               FastAPI endpoints and database records
stage4_app/backend/requirements.txt          Backend packages
stage4_app/frontend/src/App.tsx              Three React screens and user interactions
stage4_app/frontend/src/styles.css           Dashboard styles
stage4_app/frontend/package.json             React/Vite dependencies and scripts
stage4_app/frontend/pnpm-lock.yaml            Locked frontend dependencies
stage4_app/scripts/start_postgres.sh          Initialize/start local PostgreSQL
stage4_app/scripts/stop_postgres.sh           Stop the local PostgreSQL service
stage4_app/sample_data/production_shifts.csv  Clearly labeled synthetic shift records for Stage 5 demos
stage4_app/sample_data/README.md              Sample data provenance and limitations
```

## 4. Phase 2 — Bottle quality inspection

- Dataset: MVTec AD `bottle` category. Original data was obtained for this local educational project. Its CC BY-NC-SA 4.0 terms are non-commercial; do not put the dataset in GitHub or use this dataset/model for a commercial pilot without resolving the license.
- Preparation: segmentation masks are converted into YOLO boxes, good images get empty labels, and seeded train/validation/test splits are stored in `splits/`.
- Split: 176 train, 58 validation, 58 test; test includes 12 defective and 46 good images.
- Model: Ultralytics YOLO26n; 20 epochs, 640 image size, batch 4, CPU on an Apple M1.
- Saved checkpoint: `runs/detect/runs/bottle_v1/weights/best.pt`.
- Threshold: `0.15831078588962555`, selected on validation by maximum image-level F1; frozen for test and the integrated app.
- Held-out image-level test: 9/12 defective images flagged, 3 missed, 0/46 good images falsely flagged; precision 1.00, recall 0.75, F1 0.857.
- Box-level test at IoU 0.50: precision 0.375, recall 0.50. Localization is weak and some boxes are broad; every result needs human confirmation.
- Known browser/API examples: `data/yolo/images/test/test__good__000.png` gives no detection; `data/yolo/images/test/test__broken_large__004.png` is flagged with a box at about 38.3% confidence.

Full metrics, methodology, and the local one-image command are in `examples/results.md` and `README.md`.

## 5. Phase 3 — Predictive maintenance

- Dataset: AI4I 2020 from UCI, 10,000 synthetic records, CC BY 4.0. Dataset file is local at `data/ai4i2020/ai4i2020.csv` and ignored by Git.
- Target: `Machine failure`.
- Model: scikit-learn Pipeline with imputation/one-hot encoding and `RandomForestClassifier(n_estimators=400, max_depth=8, min_samples_leaf=3, class_weight="balanced_subsample", random_state=42)`.
- Split: chronological by UDI order; first 60% train, next 20% validation, final 20% test.
- Inputs (same field order used by offline scorer and FastAPI): `Type` (L/M/H), Air temperature [K], Process temperature [K], Rotational speed [rpm], Torque [Nm], Tool wear [min]. Identifiers and failure-mode columns are excluded.
- Threshold: `0.42853530125009315`, selected on validation by maximum F1 and used unchanged in the web app.
- Held-out test: 39 failures / 2,000 rows, precision 0.540, recall 0.692 (27 found, 12 missed), F1 0.607, PR-AUC 0.692, ROC-AUC 0.955, 23 false alarms among 1,961 non-failure rows.
- Saved model: `predictive_maintenance/models/ai4i_random_forest.joblib`.
- Offline commands are documented in `predictive_maintenance/README.md`.
- Known opposite-result examples: `M, 300.8 K, 312.0 K, 1274 rpm, 67.3 Nm, 159 min` → score 0.5582, above threshold; `M, 300.8 K, 312.0 K, 1443 rpm, 53.3 Nm, 151 min` → score 0.0636, below threshold.

This model screens synthetic benchmark rows. Its score is **not** a calibrated real-machine failure probability, remaining useful life, or time-to-failure estimate. Do not use it to control equipment or as a maintenance policy.

## 6. Phase 4 — Local full-stack app

### Backend/API

FastAPI loads both saved models and the original threshold files; it does not retrain either model. PostgreSQL table `prediction_runs` stores prediction kind, timestamp, input payload, result payload, pending/reviewed status, and an uploaded image path when applicable.

- `POST /api/quality/predict` — accepts JPG/PNG/WebP bottle image, validates and decodes it, invokes saved YOLO with confidence threshold 0.1583, and returns boxes/confidences.
- `POST /api/maintenance/predict` — accepts the six sensor fields and applies the same model input order and threshold as the offline demo.
- `GET /api/runs` — lists history, optionally filtered by kind or review status.
- `PATCH /api/runs/{id}/review` — marks a record reviewed.
- `GET /api/runs/{id}/image` — serves an image saved with a bottle run.
- `POST /api/production/records` — saves a manually entered production shift, rejecting duplicate line/date/shift/product records.
- `GET /api/production/records` — lists recent manually entered shifts.
- `GET /api/analytics/production` — summarizes shift output, downtime, quality, availability, performance, and OEE for a date range.
- `GET /api/analytics/production/export.csv` — exports source-filtered shift records and their derived metrics as CSV.
- `POST /api/production/sample-data` — idempotently loads the bundled synthetic shift dataset, with every imported record marked as sample data.
- `GET /health` — checks API/model/database status.
- API docs are at `http://127.0.0.1:8000/docs`.

### Frontend

React + TypeScript + Vite has four screens:

1. **Quality inspection:** upload bottle image, view model result, draw detected boxes and confidence over the image.
2. **Predictive maintenance:** enter L/M/H type plus temperatures in K, speed in rpm, torque in Nm, and wear in minutes; view score and threshold decision.
3. **Review history:** show quality and maintenance runs, filter by kind, and mark pending results reviewed.
4. **Business intelligence (Stage 5 initial slice):** manually enter shift totals and view production, reject, downtime, daily trend, and OEE summaries for a selected period.

Input screens display loading and validation/API errors. A bad image and missing sensor readings should not create database rows. UI language explicitly says predictions need human review and do not confirm a defect or failure.

### Manual verification completed

- `/docs` was used first to try both model endpoints, before constructing the screens.
- In the browser, the saved good and known defective bottle examples produced the same decisions as the offline model; the defective example showed a 38.3% confidence box.
- The two sensor examples produced 55.8% flagged and 6.4% below threshold, matching offline inference.
- A non-image file showed a file-type error. An empty sensor form identified missing readings. History stayed at eight valid saved demo records, so these invalid attempts were not stored.
- Bottle prediction run #6 was marked reviewed. FastAPI was restarted, then history was reloaded; run #6 remained reviewed in PostgreSQL.
- The frontend production build succeeded with `pnpm build`.

## Stage 5 — Business intelligence (in progress)

The initial increment adds a `production_records` table alongside the existing prediction history. A shift record contains date, line/machine name, shift name, product/SKU, planned production minutes (excluding planned breaks), unplanned downtime and its reason, total units, rejected units, and ideal cycle seconds per unit. Manual entries and sample data are source-filtered; duplicate manual line/date/shift/product rows are rejected. No sensor, MES, or ERP integration is connected.

The analytics API returns totals and daily aggregates for a requested date range. Availability is `(planned minutes - downtime minutes) / planned minutes`; performance is `(ideal cycle seconds × total units) / operating seconds`; quality is `good units / total units`; OEE is availability × performance × quality. A performance value above 100% is returned without capping and should trigger review of ideal cycle time or shift data. Empty denominators produce unavailable metrics rather than invented zero percentages.

The React screen shows these KPIs, daily production and downtime trends, downtime reasons, line/product comparisons, descriptive highlights, a recent shift log, CSV export, date/source filters, and the form for adding shift records. It explicitly labels manual versus synthetic sources; the default analytics source excludes sample records. Model predictions are not treated as actual defects, rejects, or confirmed machine failures. An 84-row synthetic dataset is bundled at `stage4_app/sample_data/production_shifts.csv` and loaded through the idempotent sample-data endpoint. It is invented demo data, not a factory dataset.

Initial checks for the Stage 5 code: frontend TypeScript/Vite production build succeeded; Python modules compiled; isolated FastAPI/SQLite checks passed for sample import/idempotence, source separation, aggregation, line/product summaries, downtime reasons, OEE arithmetic, input validation, duplicate manual shift rejection, and CSV export. An additive migration check confirmed existing shift records are preserved and receive safe defaults for new fields. The live PostgreSQL database and browser UI have not been tested with this feature. Remaining Stage 5 work includes customer agreement on metric definitions, integration with real production sources, and any operational data workflow the interviews confirm.

## 7. Start the app on the original Mac

The saved local app copy is currently under ignored path `stage4_app/tools/Postgres.app`. Another machine/account may need to install Postgres.app separately. Do not copy the large PostgreSQL database directory or model/data files to Git.

Open three VS Code terminal tabs at the project root.

**Terminal 1 — PostgreSQL:**

```bash
bash stage4_app/scripts/start_postgres.sh
```

The first run initializes a local database in ignored `stage4_app/postgres-data`; the server binds to loopback `127.0.0.1:5432`.

**Terminal 2 — FastAPI:**

```bash
source .venv/bin/activate
python -m pip install -r requirements.txt -r stage4_app/backend/requirements.txt
uvicorn app.main:app --app-dir stage4_app/backend --host 127.0.0.1 --port 8000
```

**Terminal 3 — React:**

```bash
cd stage4_app/frontend
pnpm install --frozen-lockfile
pnpm dev --host 127.0.0.1
```

Visit `http://127.0.0.1:5173` for the dashboard and `http://127.0.0.1:8000/docs` for the API. Stop FastAPI and Vite with Control+C; stop PostgreSQL with `bash stage4_app/scripts/stop_postgres.sh`.

Model paths can be overridden with `BOTTLE_MODEL_PATH` and `MAINTENANCE_MODEL_PATH`; database URL and upload directory can be overridden with `DATABASE_URL` and `UPLOAD_DIR`. Never put passwords or secrets in source control. `.gitignore` excludes data, run outputs, model weights, joblib models, `.env` files, secrets, uploads, node_modules, PostgreSQL files, and the copied Postgres.app bundle.

## 8. Transfer this project to another ChatGPT account

The new account will not automatically receive this chat's context or this local workspace. In the new chat:

1. Upload this `PROJECT_HANDOFF.md` and `README.md`.
2. Also provide the actual project source folder (for example through the new account's connected workspace or a private repository). The handoff file is context, not a substitute for source code.
3. Keep the datasets and trained models available locally for inference. They are intentionally ignored by Git; do not upload licensed MVTec data or weights to a public repository. If they cannot be transferred, the app cannot run its existing predictions without obtaining/rebuilding the permitted artifacts.
4. Paste this request:

> This is my IndustrialAI project. Read the attached PROJECT_HANDOFF.md and README.md, then inspect the project files before making changes. Continue from the current state; do not retrain either model. Phase 4 (FastAPI + PostgreSQL + React review app) is implemented and manually verified. Phase 5 is in progress with manual shift records, synthetic sample data, production summaries, trends, and OEE; continue its customer validation, production data integrations, and reporting. Phases 6 (digital consulting/ROI) and 7 (final testing/deployment) remain. First confirm which files and model artifacts are available in this workspace. Preserve the existing model thresholds, field names/units, data/licensing restrictions, and human-review wording unless I explicitly ask to change them. I use VS Code and prefer clear, step-by-step explanations.

If the next ChatGPT workspace has no access to the project folder, attach the source code there or open that account's coding workspace on the project before asking it to continue.
