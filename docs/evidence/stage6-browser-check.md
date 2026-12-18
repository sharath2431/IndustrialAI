# Stage 6 browser check

Date: 2026-12-18

## Test setup

- Started the Stage 6 backend against the isolated PostgreSQL database `industrialai_stage6_dev_20261218`; startup created the application schema there.
- Seeded one row from the previously checked Stage 5 test-shift fixture. The existing Stage 5 database was not changed.
- Opened the Stage 6 frontend on a separate local port.
- The browser UI was at `http://127.0.0.1:5175` and proxied to the isolated Stage 6 backend on port `8002`.

## Evidence-to-recommendation flow

- Filtered to 2026-12-18, Test Bottle Line, Day, 500 mL PET Bottle, manual source.
- The report showed one shift, 10/60 minutes logged as Equipment fault, 50 minutes run time, 20 rejects, 83.33% availability, 100% performance, 80% quality, and 66.67% OEE.
- The recommendation cited the shift, asked the shift lead and maintenance lead to compare stop timestamps with operator notes and work orders, and asked for 10 comparable shifts before choosing a fix. It said the entry is not a diagnosis, recurring-fault evidence, or proof of savings.
- The source CSV link retained the report date, line, product, and source filters.

## Assessment, calculator, and report

- The assessment covered production data capture, maintenance logs, reject coding, and review ownership with known / unknown / verify / ask fields and no demo-derived maturity score.
- ROI used 5 base minutes, 40 shifts/month, €120/hour, €1,000 setup, €50/month running cost, bounded by the fixture’s 10 recorded fault minutes. Results matched: low €110 net/month and 9.1-month payback; base €350 and 2.9 months; high €590 and 1.7 months. Base first-year ROI was 320%.
- An 11-minute recovery assumption was rejected by the form; a blank recovery input was rejected rather than read as zero.
- The printable report contains the same evidence snapshot, recommendation, ranked actions, assessment, scenario results, owners, KPIs, limitations, and pilot plan.

## Empty and separated-data states

- A nonmatching line returned zero shifts and showed no old 83.33% availability or recommendation.
- A nonmatching product returned zero shifts and showed no old metrics or recommendation.
- Loaded 84 synthetic shifts through the Stage 5 sample-data control. The Stage 5 screen labeled them synthetic/demo; the Stage 6 source selector kept them separate from the manual test fixture and labeled the sample report Demo data.
- Returned the advisor view to the manual test fixture after the checks.

## Code checks

- `python3 -m unittest discover -s tests -v`: 6 rule and ROI tests passed.
- `python3 -m py_compile stage4_app/backend/app/main.py stage4_app/backend/app/advisor.py`: passed.
- Frontend production build (`pnpm build`): passed.
