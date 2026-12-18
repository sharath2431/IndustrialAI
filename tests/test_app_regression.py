"""Cross-stage regression coverage using disposable SQLite and deterministic model stubs."""

import asyncio
import io
import tempfile
import unittest
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import cv2
import numpy as np
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool
from starlette.datastructures import Headers, UploadFile

from stage4_app.backend.app import main


class StubBottleModel:
    def predict(self, **_kwargs):
        box = SimpleNamespace(xyxy=np.array([[5.0, 6.0, 20.0, 25.0]]), conf=np.array([0.91]))
        return [SimpleNamespace(boxes=[box])]


class StubMaintenanceModel:
    def predict_proba(self, _rows):
        return np.array([[0.08, 0.92]])


class AppRegressionTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite+pysqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        main.Base.metadata.create_all(self.engine)
        self.db = Session(self.engine, expire_on_commit=False)
        self.uploads = tempfile.TemporaryDirectory()
        self.old_upload_dir = main.UPLOAD_DIR
        self.old_quality_model = main.quality_model
        self.old_maintenance_model = main.maintenance_model
        self.old_quality_threshold = main.quality_threshold
        self.old_maintenance_threshold = main.maintenance_threshold
        main.UPLOAD_DIR = Path(self.uploads.name)
        main.quality_model = StubBottleModel()
        main.maintenance_model = StubMaintenanceModel()
        main.quality_threshold = 0.15
        main.maintenance_threshold = 0.42

    def tearDown(self):
        main.UPLOAD_DIR = self.old_upload_dir
        main.quality_model = self.old_quality_model
        main.maintenance_model = self.old_maintenance_model
        main.quality_threshold = self.old_quality_threshold
        main.maintenance_threshold = self.old_maintenance_threshold
        self.db.close()
        self.engine.dispose()
        self.uploads.cleanup()

    def test_quality_maintenance_production_and_advisor_share_expected_contracts(self):
        # Stage 2 inference adapter → Stage 4 persisted prediction → review history.
        ok, png = cv2.imencode(".png", np.zeros((32, 32, 3), dtype=np.uint8))
        self.assertTrue(ok)
        upload = UploadFile(
            file=io.BytesIO(png.tobytes()),
            filename="test-bottle.png",
            headers=Headers({"content-type": "image/png"}),
        )
        quality_run = asyncio.run(main.quality_predict(upload, self.db))
        self.assertTrue(quality_run.result["flagged"])
        self.assertEqual(len(quality_run.result["detections"]), 1)

        # Stage 3 inference adapter → same persisted history contract.
        reading = main.SensorReading(
            machine_type="M", air_temperature_k=300.8, process_temperature_k=312.0,
            rotational_speed_rpm=1274, torque_nm=67.3, tool_wear_min=159,
        )
        maintenance_run = main.maintenance_predict(reading, self.db)
        self.assertTrue(maintenance_run.result["flagged"])
        history = main.list_runs(kind=None, review_status=None, limit=100, offset=0, db=self.db)
        self.assertEqual({row.kind for row in history}, {"quality", "maintenance"})

        # Stage 5 stores the demo shift and supplies authoritative metrics.
        shift = main.ProductionRecordIn(
            production_date=date(2026, 12, 18), line_name="Test Bottle Line", shift_name="Day",
            product_name="500 mL PET Bottle", planned_minutes=60, downtime_minutes=10,
            downtime_reason="Equipment fault", total_units=100, rejected_units=20,
            ideal_cycle_seconds=30,
        )
        saved = main.create_production_record(shift, self.db)
        self.assertEqual(saved["planned_minutes"] - saved["downtime_minutes"], 50)
        analytics = main.get_production_analytics(
            start=date(2026, 12, 18), end=date(2026, 12, 18), source="entered",
            line_name="Test Bottle Line", product_name="500 mL PET Bottle", db=self.db,
        )
        self.assertEqual(analytics["totals"]["availability_pct"], 83.33)
        self.assertEqual(analytics["totals"]["performance_pct"], 100.0)
        self.assertEqual(analytics["totals"]["quality_pct"], 80.0)
        self.assertEqual(analytics["totals"]["oee_pct"], 66.67)

        # Stage 6 recommendation and ROI remain tied to that selected Stage 5 scope.
        report = main.get_advisor_assessment(
            start=date(2026, 12, 18), end=date(2026, 12, 18), source="entered",
            line_name="Test Bottle Line", product_name="500 mL PET Bottle", db=self.db,
        )
        self.assertEqual(report["recommendation"]["status"], "matched")
        self.assertEqual(report["recommendation"]["record_refs"], [saved["id"]])
        self.assertTrue(report["snapshot"]["demo_data"])

        roi = main.ROIInput(
            start=date(2026, 12, 18), end=date(2026, 12, 18), source="entered",
            line_name="Test Bottle Line", product_name="500 mL PET Bottle",
            recovered_minutes_per_shift=5, comparable_shifts_per_month=40,
            value_per_recovered_hour=120, one_time_cost=1000, monthly_running_cost=50,
        )
        scenarios = main.get_roi_scenarios(roi, self.db)["scenarios"]
        self.assertEqual(scenarios[1]["net_monthly_benefit"], 350)
        self.assertEqual(scenarios[1]["simple_first_year_roi_pct"], 320)

        empty_report = main.get_advisor_assessment(
            start=date(2026, 12, 18), end=date(2026, 12, 18), source="entered",
            line_name="No matching line", product_name=None, db=self.db,
        )
        self.assertEqual(empty_report["recommendation"]["status"], "insufficient_data")
        self.assertIsNone(empty_report["snapshot"]["totals"]["oee_pct"])


if __name__ == "__main__":
    unittest.main()
