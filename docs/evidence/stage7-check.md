# Stage 7 local acceptance record

Date: 2026-12-18  
Starting point: Stage 6 commit `aa8dd9d`  
Result: **Local prototype acceptance passed.** Production deployment is outside this check.

## Build and startup

- `docker compose config --quiet`: passed.
- `docker compose up --build -d`: frontend and backend images built; PostgreSQL 18 initialized in a newly created Compose volume; API loaded both local models; all three services started healthy/running.
- `/health` through both API port 18000 and web proxy port 18080 returned `{"status":"ok","database":"connected","quality_model":true,"maintenance_model":true}`.
- The pre-existing local development API occupied host port 8000. This test stack uses loopback ports 18000 (API) and 18080 (web), and did not stop or change that service.
- First web request exposed a missing Nginx static root and returned HTTP 500. The config was corrected, image rebuilt, and the UI then returned HTTP 200 with the application shell.

## Regression and browser checks

- `.venv/bin/python -m unittest discover -s tests -v`: passed, 7 tests. Includes advisor rules/ROI and cross-stage regression with deterministic model stubs and in-memory SQLite.
- `pnpm --dir stage4_app/frontend build`: passed (TypeScript and Vite production build).
- `python3 -m compileall -q stage4_app/backend/app tests`: passed.
- `git diff --check`: passed.
- Fresh manual Stage 5 view started empty with zero rows and no errors. Entered 2026-12-18 / Test Bottle Line / Day / 500 mL PET Bottle: planned 60 min, downtime 10 min (Equipment fault), ideal cycle 30 sec, 100 total, 80 good. The dashboard showed 50 min run, 20 rejects, 83.33% availability, 100% performance, 80% quality, 66.67% OEE, and 10 min for Equipment fault.
- Refresh retained exactly one manual shift. The invalid 101-good / 100-total attempt showed validation feedback and added no row. Re-saving the original shift identifiers showed duplicate feedback and retained the same single row and totals.
- Line and product filter API checks with non-matching values returned zero units and null OEE (no stale metrics).
- Synthetic data loaded as 84 clearly labeled sample rows. Manual-only mode continued to show exactly one entered shift and 66.67% OEE. The exported manual-only CSV contains one row and matches dashboard fields; see [`stage7-manual-only.csv`](stage7-manual-only.csv).
- Browser smoke checks confirmed the quality inference path accepts an uploaded test image and saves Run #2. The selected image is labeled `broken_small`, but the model returned “No defect detected”: this is a model false negative, not an app transport error. Existing holdout metrics also show image-level recall 75% and box-level recall 50% (box-level precision 37.5%); Stage 2 model accuracy needs further review before operational use. The maintenance inference path saved Run #1. The Stage 6 recommendation/evidence links, SME process assessment, pilot plan, and low/base/high ROI results (32%, 320%, 608% simple first-year ROI) rendered successfully.
- Database counts at check end: 85 production records (1 manual, 84 sample) and 2 saved prediction runs. All are in the new disposable Stage 7 Compose database.

## Scope and limits

This check did not connect to, modify, or migrate the pre-existing PostgreSQL database; the existing Stage 4/6 service was left running. No model was retrained and no real factory data was used. The stack is bound to loopback and uses demo/test records. The local deployment checks pass, but the observed Stage 2 false negative and existing detection metrics prevent interpreting this as a quality-model release signoff. Authentication, TLS, backups, monitoring, production hosting, and operational approvals are also outside local acceptance and are required before real factory deployment.
