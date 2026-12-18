from __future__ import annotations
import csv
import io
import json
import os
import uuid
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Literal

import cv2
import numpy as np
import joblib
from fastapi import Depends, FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy import Boolean, Date, DateTime, Float, Integer, JSON, String, create_engine, inspect, select, text
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker
from ultralytics import YOLO
from .advisor import ASSESSMENT, build_recommendation, calculate_roi

ROOT = Path(__file__).resolve().parents[3]
BACKEND_DIR = Path(__file__).resolve().parents[1]
UPLOAD_DIR = Path(os.getenv("UPLOAD_DIR", BACKEND_DIR / "uploads"))
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql+psycopg://localhost:5432/industrialai")
QUALITY_MODEL_PATH = Path(os.getenv("BOTTLE_MODEL_PATH", ROOT / "runs/detect/runs/bottle_v1/weights/best.pt"))
BODY_MODEL_PATH = Path(os.getenv("BOTTLE_BODY_MODEL_PATH", ROOT / "runs/detect/runs/body_inspection_v2/weights/best.pt"))
CAP_MODEL_PATH = Path(os.getenv("BOTTLE_CAP_MODEL_PATH", ROOT / "runs/detect/runs/cap_inspection_v2/weights/best.pt"))
MAINT_MODEL_PATH = Path(os.getenv("MAINTENANCE_MODEL_PATH", ROOT / "predictive_maintenance/models/ai4i_random_forest.joblib"))
QUALITY_EVAL_PATH = ROOT / "examples/evaluation.json"
BODY_EVAL_PATH = ROOT / "examples/body_evaluation.json"
CAP_EVAL_PATH = ROOT / "examples/cap_evaluation.json"
MAINT_METRICS_PATH = ROOT / "predictive_maintenance/results/baseline_metrics.json"
MAX_UPLOAD_BYTES = 12 * 1024 * 1024
SAMPLE_PRODUCTION_PATH = ROOT / "stage4_app" / "sample_data" / "production_shifts.csv"

engine = create_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

class Base(DeclarativeBase):
    pass

class PredictionRun(Base):
    __tablename__ = "prediction_runs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    kind: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc), index=True)
    input_payload: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    outcome: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    review_status: Mapped[str] = mapped_column(String(24), nullable=False, default="pending", index=True)
    image_path: Mapped[str | None] = mapped_column(String(512), nullable=True)

class ProductionRecord(Base):
    __tablename__ = "production_records"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    production_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    line_name: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    shift_name: Mapped[str] = mapped_column(String(40), nullable=False)
    product_name: Mapped[str] = mapped_column(String(80), nullable=False, default="Unspecified", server_default="Unspecified")
    planned_minutes: Mapped[float] = mapped_column(Float, nullable=False)
    downtime_minutes: Mapped[float] = mapped_column(Float, nullable=False)
    downtime_reason: Mapped[str] = mapped_column(String(80), nullable=False, default="Not recorded", server_default="Not recorded")
    total_units: Mapped[int] = mapped_column(Integer, nullable=False)
    rejected_units: Mapped[int] = mapped_column(Integer, nullable=False)
    ideal_cycle_seconds: Mapped[float] = mapped_column(Float, nullable=False)
    is_sample: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=text("false"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))

class SensorReading(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    machine_type: Literal["L", "M", "H"] = Field(description="AI4I product type");
    air_temperature_k: float = Field(ge=0, description="Air temperature in kelvin")
    process_temperature_k: float = Field(ge=0, description="Process temperature in kelvin")
    rotational_speed_rpm: float = Field(ge=0, description="Rotational speed in rpm")
    torque_nm: float = Field(ge=0, description="Torque in newton metres")
    tool_wear_min: float = Field(ge=0, description="Tool wear in minutes")

class ReviewUpdate(BaseModel):
    review_status: Literal["reviewed"] = "reviewed"

class PredictionOut(BaseModel):
    id: int
    kind: str
    created_at: datetime
    input: dict[str, Any]
    result: dict[str, Any]
    review_status: str
    image_url: str | None = None

class ProductionRecordIn(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    production_date: date
    line_name: str = Field(min_length=1, max_length=80)
    shift_name: str = Field(min_length=1, max_length=40)
    product_name: str = Field(default="Unspecified", min_length=1, max_length=80)
    planned_minutes: float = Field(gt=0, le=1440)
    downtime_minutes: float = Field(ge=0, le=1440)
    downtime_reason: str = Field(default="Not recorded", min_length=1, max_length=80)
    total_units: int = Field(ge=0, le=100_000_000)
    rejected_units: int = Field(ge=0, le=100_000_000)
    ideal_cycle_seconds: float = Field(gt=0, le=86400)

    @field_validator("line_name", "shift_name", "product_name", "downtime_reason")
    @classmethod
    def trim_names(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Must contain at least one non-space character")
        return value

    @model_validator(mode="after")
    def validate_counts_and_time(self):
        if self.downtime_minutes > self.planned_minutes:
            raise ValueError("Downtime cannot exceed planned production time")
        if self.downtime_minutes > 0 and self.downtime_reason in {"Not recorded", "No downtime"}:
            raise ValueError("Select a downtime reason when downtime is greater than zero")
        if self.downtime_minutes == 0:
            self.downtime_reason = "No downtime"
        if self.rejected_units > self.total_units:
            raise ValueError("Rejected units cannot exceed total units")
        return self

class ProductionRecordOut(BaseModel):
    id: int
    production_date: date
    line_name: str
    shift_name: str
    product_name: str
    planned_minutes: float
    downtime_minutes: float
    downtime_reason: str
    total_units: int
    rejected_units: int
    good_units: int
    ideal_cycle_seconds: float
    is_sample: bool
    availability_pct: float | None
    performance_pct: float | None
    quality_pct: float | None
    oee_pct: float | None
    created_at: datetime

class ROIInput(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    start: date
    end: date
    source: Literal["entered", "sample"] = "entered"
    line_name: str | None = None
    product_name: str | None = None
    recovered_minutes_per_shift: float = Field(gt=0, le=1440)
    comparable_shifts_per_month: float = Field(gt=0, le=10000)
    value_per_recovered_hour: float = Field(ge=0, le=10_000_000)
    one_time_cost: float = Field(ge=0, le=100_000_000)
    monthly_running_cost: float = Field(ge=0, le=10_000_000)

    @model_validator(mode="after")
    def dates_are_ordered(self):
        if self.start > self.end:
            raise ValueError("Start date must be on or before end date")
        return self


def production_metrics(rows: list[ProductionRecord]) -> dict[str, Any]:
    planned = sum(row.planned_minutes for row in rows)
    downtime = sum(row.downtime_minutes for row in rows)
    total = sum(row.total_units for row in rows)
    rejected = sum(row.rejected_units for row in rows)
    good = total - rejected
    run_minutes = planned - downtime
    ideal_run_seconds = sum(row.ideal_cycle_seconds * row.total_units for row in rows)
    availability = (run_minutes / planned) if planned else None
    performance = (ideal_run_seconds / (run_minutes * 60)) if run_minutes else None
    quality = (good / total) if total else None
    oee = availability * performance * quality if availability is not None and performance is not None and quality is not None else None
    return {
        "planned_minutes": round(planned, 2), "downtime_minutes": round(downtime, 2),
        "run_minutes": round(run_minutes, 2), "total_units": total, "good_units": good,
        "rejected_units": rejected, "availability_pct": round(availability * 100, 2) if availability is not None else None,
        "performance_pct": round(performance * 100, 2) if performance is not None else None,
        "quality_pct": round(quality * 100, 2) if quality is not None else None,
        "oee_pct": round(oee * 100, 2) if oee is not None else None,
    }


def production_record_out(row: ProductionRecord) -> dict[str, Any]:
    metrics = production_metrics([row])
    return {
        "id": row.id, "production_date": row.production_date, "line_name": row.line_name,
        "shift_name": row.shift_name, "product_name": row.product_name,
        "planned_minutes": row.planned_minutes, "downtime_minutes": row.downtime_minutes,
        "downtime_reason": row.downtime_reason, "total_units": row.total_units,
        "rejected_units": row.rejected_units, "good_units": row.total_units - row.rejected_units,
        "ideal_cycle_seconds": row.ideal_cycle_seconds, "is_sample": row.is_sample,
        "availability_pct": metrics["availability_pct"],
        "performance_pct": metrics["performance_pct"], "quality_pct": metrics["quality_pct"],
        "oee_pct": metrics["oee_pct"], "created_at": row.created_at,
    }


def safe_csv_text(value: Any) -> str:
    text_value = str(value)
    probe = text_value.lstrip(" \t\r\n")
    if text_value.startswith(("\t", "\r", "\n")) or probe.startswith(("=", "+", "-", "@")):
        return "'" + text_value
    return text_value


def ensure_database_schema() -> None:
    Base.metadata.create_all(bind=engine)
    # create_all does not add columns to a production_records table created by an earlier Stage 5 build.
    if "production_records" in inspect(engine).get_table_names():
        columns = {column["name"] for column in inspect(engine).get_columns("production_records")}
        if "is_sample" not in columns:
            with engine.begin() as connection:
                connection.execute(text("ALTER TABLE production_records ADD COLUMN is_sample BOOLEAN NOT NULL DEFAULT FALSE"))
        for name, statement in (
            ("product_name", "ALTER TABLE production_records ADD COLUMN product_name VARCHAR(80) NOT NULL DEFAULT 'Unspecified'"),
            ("downtime_reason", "ALTER TABLE production_records ADD COLUMN downtime_reason VARCHAR(80) NOT NULL DEFAULT 'Not recorded'"),
        ):
            if name not in columns:
                with engine.begin() as connection:
                    connection.execute(text(statement))

app = FastAPI(title="IndustrialAI Local API", version="1.0.0", description="Human-review prototypes using the saved Stage 2 and Stage 3 models. Predictions are not confirmed defects/failures.")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])
quality_model: YOLO | None = None
body_model: YOLO | None = None
cap_model: YOLO | None = None
maintenance_model: Any = None
quality_threshold = 0.15831078588962555
body_threshold = 0.25
cap_threshold = 0.25
maintenance_threshold = 0.42853530125009315


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def row_out(row: PredictionRun) -> PredictionOut:
    return PredictionOut(id=row.id, kind=row.kind, created_at=row.created_at, input=row.input_payload, result=row.outcome, review_status=row.review_status, image_url=f"/api/runs/{row.id}/image" if row.image_path else None)

@app.on_event("startup")
def startup():
    global quality_model, body_model, cap_model, maintenance_model, quality_threshold, body_threshold, cap_threshold, maintenance_threshold
    if not QUALITY_MODEL_PATH.exists():
        raise RuntimeError(f"Bottle model not found: {QUALITY_MODEL_PATH}")
    if not MAINT_MODEL_PATH.exists():
        raise RuntimeError(f"Maintenance model not found: {MAINT_MODEL_PATH}")
    quality_model = YOLO(str(QUALITY_MODEL_PATH))
    # The body detector is optional until the new dataset has been trained and evaluated.
    for view, model_path, evaluation_path in (
        ("body", BODY_MODEL_PATH, BODY_EVAL_PATH),
        ("cap", CAP_MODEL_PATH, CAP_EVAL_PATH),
    ):
        if model_path.is_file() and evaluation_path.is_file():
            evaluation = json.loads(evaluation_path.read_text())
            if evaluation.get("inspection_view") != view or evaluation.get("test_split") != "test":
                continue
            if evaluation.get("deployment_ready") is not True or evaluation.get("confidence_threshold") is None:
                continue
            threshold = float(evaluation["confidence_threshold"])
            if not 0 < threshold < 1:
                continue
            if view == "body":
                body_model, body_threshold = YOLO(str(model_path)), threshold
            else:
                cap_model, cap_threshold = YOLO(str(model_path)), threshold
    maintenance_model = joblib.load(MAINT_MODEL_PATH)
    if QUALITY_EVAL_PATH.exists():
        quality_threshold = float(json.loads(QUALITY_EVAL_PATH.read_text())["confidence_threshold"])
    if MAINT_METRICS_PATH.exists():
        maintenance_threshold = float(json.loads(MAINT_METRICS_PATH.read_text())["validation"]["threshold"])
    ensure_database_schema()

@app.get("/health")
def health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    views = ["bottom"] if quality_model is not None else []
    if body_model is not None: views.append("body")
    if cap_model is not None: views.append("cap")
    return {"status": "ok", "database": "connected", "quality_model": quality_model is not None, "body_model": body_model is not None, "cap_model": cap_model is not None, "maintenance_model": maintenance_model is not None, "inspection_views": views}

@app.post("/api/quality/predict", response_model=PredictionOut, tags=["Quality Inspection"])
async def quality_predict(file: UploadFile = File(..., description="JPG, PNG, or WebP bottle image"), db: Session = Depends(get_db), view: Literal["bottom", "body", "cap"] = "bottom"):
    model = {"bottom": quality_model, "body": body_model, "cap": cap_model}[view]
    threshold = {"bottom": quality_threshold, "body": body_threshold, "cap": cap_threshold}[view]
    if model is None:
        raise HTTPException(503, f"Bottle-{view} inspection is not ready. Train and evaluate its view-specific model first.")
    allowed = {"image/jpeg", "image/png", "image/webp"}
    if file.content_type not in allowed:
        raise HTTPException(400, "Upload a JPG, PNG, or WebP image")
    blob = await file.read(MAX_UPLOAD_BYTES + 1)
    if not blob:
        raise HTTPException(400, "The uploaded file is empty")
    if len(blob) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "Image exceeds the 12 MB upload limit")
    image = cv2.imdecode(np.frombuffer(blob, dtype=np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        raise HTTPException(400, "Could not decode this image. Upload a valid JPG, PNG, or WebP file")
    height, width = image.shape[:2]
    if width > 8000 or height > 8000:
        raise HTTPException(400, "Image dimensions must be 8000 pixels or less")
    ext = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}[file.content_type]
    saved_path = UPLOAD_DIR / f"{uuid.uuid4().hex}{ext}"
    saved_path.write_bytes(blob)
    try:
        prediction = model.predict(source=image, conf=threshold, imgsz=640, device="cpu", verbose=False)[0]
        detections = []
        if prediction.boxes is not None:
            for box in prediction.boxes:
                x1, y1, x2, y2 = [float(v) for v in box.xyxy[0].tolist()]
                confidence = float(box.conf[0])
                box_classes = getattr(box, "cls", None)
                class_id = int(box_classes[0]) if box_classes is not None else 0
                names_value = getattr(model, "names", {})
                names = names_value if isinstance(names_value, dict) else dict(enumerate(names_value))
                detections.append({"label": str(names.get(class_id, "defect")) if view != "bottom" else "defect", "confidence": confidence, "box_xyxy": [x1, y1, x2, y2]})
        flagged = bool(detections)
        notice = {"bottom": "Bottle-bottom prediction only; this model was trained on bottle-bottom images. Human review required.", "body": "Bottle-body surface prediction; product and camera differences may change performance. Human review required.", "cap": "Bottle-cap prediction; cap style, material, lighting, and camera differences may change performance. Human review required."}[view]
        outcome = {"flagged": flagged, "status": "possible_defect" if flagged else "no_defect_detected", "inspection_view": view, "confidence_threshold": threshold, "detections": detections, "image_width": width, "image_height": height, "notice": notice}
        row = PredictionRun(kind="quality", input_payload={"filename": Path(file.filename or "bottle-image").name, "content_type": file.content_type, "inspection_view": view, "image_width": width, "image_height": height}, outcome=outcome, review_status="pending", image_path=str(saved_path))
        db.add(row); db.commit(); db.refresh(row)
        return row_out(row)
    except HTTPException:
        saved_path.unlink(missing_ok=True); raise
    except Exception as exc:
        db.rollback(); saved_path.unlink(missing_ok=True)
        raise HTTPException(500, f"Quality prediction failed: {exc}") from exc

@app.post("/api/maintenance/predict", response_model=PredictionOut, tags=["Predictive Maintenance"])
def maintenance_predict(reading: SensorReading, db: Session = Depends(get_db)):
    if maintenance_model is None:
        raise HTTPException(503, "Maintenance model is not loaded")
    values = [reading.machine_type, reading.air_temperature_k, reading.process_temperature_k, reading.rotational_speed_rpm, reading.torque_nm, reading.tool_wear_min]
    try:
        score = float(maintenance_model.predict_proba([values])[0, 1])
        flagged = score >= maintenance_threshold
        outcome = {"flagged": flagged, "status": "flag_for_review" if flagged else "below_demo_threshold", "model_score": score, "validation_threshold": maintenance_threshold, "notice": "AI4I synthetic-data model score; not a calibrated real-world failure probability. Human review required."}
        row = PredictionRun(kind="maintenance", input_payload=reading.model_dump(), outcome=outcome, review_status="pending")
        db.add(row); db.commit(); db.refresh(row)
        return row_out(row)
    except Exception as exc:
        db.rollback()
        raise HTTPException(500, f"Maintenance prediction failed: {exc}") from exc

@app.get("/api/runs", response_model=list[PredictionOut], tags=["History"])
def list_runs(kind: Literal["quality", "maintenance"] | None = None, review_status: Literal["pending", "reviewed"] | None = None, limit: int = Query(100, ge=1, le=500), offset: int = Query(0, ge=0), db: Session = Depends(get_db)):
    stmt = select(PredictionRun).order_by(PredictionRun.created_at.desc(), PredictionRun.id.desc()).limit(limit).offset(offset)
    if kind: stmt = stmt.where(PredictionRun.kind == kind)
    if review_status: stmt = stmt.where(PredictionRun.review_status == review_status)
    return [row_out(r) for r in db.scalars(stmt).all()]

@app.patch("/api/runs/{run_id}/review", response_model=PredictionOut, tags=["History"])
def mark_reviewed(run_id: int, payload: ReviewUpdate, db: Session = Depends(get_db)):
    row = db.get(PredictionRun, run_id)
    if row is None: raise HTTPException(404, "Prediction run not found")
    row.review_status = payload.review_status
    db.commit(); db.refresh(row)
    return row_out(row)

@app.get("/api/runs/{run_id}/image", tags=["History"])
def get_run_image(run_id: int, db: Session = Depends(get_db)):
    row = db.get(PredictionRun, run_id)
    if row is None or not row.image_path: raise HTTPException(404, "Image not found for this run")
    path = Path(row.image_path)
    if not path.is_file(): raise HTTPException(404, "Saved image file is missing")
    return FileResponse(path, media_type=row.input_payload.get("content_type", "application/octet-stream"), filename=Path(row.input_payload.get("filename", "image")).name)

@app.post("/api/production/records", response_model=ProductionRecordOut, tags=["Production Analytics"])
def create_production_record(payload: ProductionRecordIn, db: Session = Depends(get_db)):
    duplicate = db.scalar(select(ProductionRecord.id).where(
        ProductionRecord.production_date == payload.production_date,
        ProductionRecord.line_name == payload.line_name,
        ProductionRecord.shift_name == payload.shift_name,
        ProductionRecord.product_name == payload.product_name,
        ProductionRecord.is_sample.is_(False),
    ))
    if duplicate is not None:
        raise HTTPException(409, "A manually entered record already exists for this line, date, and shift")
    row = ProductionRecord(**payload.model_dump(), is_sample=False)
    db.add(row)
    db.commit()
    db.refresh(row)
    return production_record_out(row)

@app.get("/api/production/records", response_model=list[ProductionRecordOut], tags=["Production Analytics"])
def list_production_records(limit: int = Query(100, ge=1, le=500), source: Literal["entered", "sample", "all"] = "entered", db: Session = Depends(get_db)):
    stmt = select(ProductionRecord)
    if source == "entered": stmt = stmt.where(ProductionRecord.is_sample.is_(False))
    elif source == "sample": stmt = stmt.where(ProductionRecord.is_sample.is_(True))
    rows = db.scalars(stmt.order_by(ProductionRecord.production_date.desc(), ProductionRecord.id.desc()).limit(limit)).all()
    return [production_record_out(row) for row in rows]

@app.get("/api/analytics/production", tags=["Production Analytics"])
def get_production_analytics(start: date | None = None, end: date | None = None, source: Literal["entered", "sample", "all"] = "entered", line_name: str | None = None, product_name: str | None = None, db: Session = Depends(get_db)):
    end_date = end or date.today()
    start_date = start or (end_date - timedelta(days=29))
    if start_date > end_date:
        raise HTTPException(422, "Start date must be on or before end date")
    stmt = (
        select(ProductionRecord)
        .where(ProductionRecord.production_date >= start_date, ProductionRecord.production_date <= end_date)
    )
    if source == "entered": stmt = stmt.where(ProductionRecord.is_sample.is_(False))
    elif source == "sample": stmt = stmt.where(ProductionRecord.is_sample.is_(True))
    source_rows = db.scalars(stmt.order_by(ProductionRecord.production_date, ProductionRecord.id)).all()
    available_lines = sorted({row.line_name for row in source_rows})
    available_products = sorted({row.product_name for row in source_rows})
    rows = [row for row in source_rows if (not line_name or row.line_name == line_name) and (not product_name or row.product_name == product_name)]
    by_day: dict[date, list[ProductionRecord]] = defaultdict(list)
    by_line: dict[str, list[ProductionRecord]] = defaultdict(list)
    by_product: dict[str, list[ProductionRecord]] = defaultdict(list)
    by_reason: dict[str, list[ProductionRecord]] = defaultdict(list)
    for row in rows:
        by_day[row.production_date].append(row)
        by_line[row.line_name].append(row)
        by_product[row.product_name].append(row)
        if row.downtime_minutes > 0:
            by_reason[row.downtime_reason].append(row)
    daily = [{"date": day, **production_metrics(day_rows)} for day, day_rows in sorted(by_day.items())]
    line_totals = [{"line_name": name, "record_count": len(items), **production_metrics(items)} for name, items in sorted(by_line.items())]
    product_totals = [{"product_name": name, "record_count": len(items), **production_metrics(items)} for name, items in sorted(by_product.items())]
    downtime_reasons = [
        {"reason": name, "minutes": round(sum(row.downtime_minutes for row in items), 2), "records": len(items)}
        for name, items in sorted(by_reason.items(), key=lambda item: sum(row.downtime_minutes for row in item[1]), reverse=True)
    ]
    highlights = []
    if not rows:
        highlights.append("No shift records exist for this source and period.")
    else:
        if downtime_reasons:
            top_reason = downtime_reasons[0]
            highlights.append(f"Most recorded downtime: {top_reason['reason']} ({top_reason['minutes']:.0f} minutes across {top_reason['records']} shifts).")
        rejected = sum(row.rejected_units for row in rows)
        if rejected:
            highlights.append(f"{rejected:,} rejected units are recorded; compare the affected lines, products, and shifts before deciding on corrective action.")
        if (production_metrics(rows)["performance_pct"] or 0) > 100:
            highlights.append("Performance exceeds 100%; verify ideal cycle times and shift entries before interpreting OEE.")
        if not highlights:
            highlights.append("No downtime or rejected units were recorded; confirm the source records are complete.")
    recent = sorted(rows, key=lambda row: (row.production_date, row.id), reverse=True)[:20]
    return {
        "start_date": start_date, "end_date": end_date, "record_count": len(rows),
        "source": source,
        "line_name": line_name, "product_name": product_name,
        "available_lines": available_lines, "available_products": available_products,
        "data_source": "synthetic sample records" if source == "sample" else "manually entered shift records" if source == "entered" else "combined sample and manually entered records",
        "totals": production_metrics(rows), "daily": daily,
        "by_line": line_totals, "by_product": product_totals,
        "downtime_reasons": downtime_reasons, "highlights": highlights,
        "recent_records": [production_record_out(row) for row in recent],
        "metric_notes": [
            "Planned minutes should exclude scheduled breaks and planned stops; downtime is unplanned stoppage within planned production time.",
            "Availability = (planned minutes - unplanned downtime minutes) / planned minutes.",
            "Performance = ideal cycle seconds × total units / operating seconds.",
            "Quality = good units / total units; OEE = availability × performance × quality.",
            "Performance above 100% can indicate an incorrect ideal cycle time or shift entry.",
            "These figures describe entered shift records; they do not come from connected factory equipment.",
        ],
    }

@app.post("/api/production/sample-data", tags=["Production Analytics"])
def load_sample_production_data(db: Session = Depends(get_db)):
    if not SAMPLE_PRODUCTION_PATH.is_file():
        raise HTTPException(404, "The bundled production sample dataset is missing")
    with SAMPLE_PRODUCTION_PATH.open(newline="", encoding="utf-8") as source_file:
        records = [ProductionRecordIn(**row) for row in csv.DictReader(source_file)]
    if not records:
        raise HTTPException(500, "The bundled production sample dataset is empty")
    sample_exists = db.scalar(select(ProductionRecord.id).where(ProductionRecord.is_sample.is_(True)).limit(1))
    dates = [record.production_date for record in records]
    if sample_exists is not None:
        return {"loaded": 0, "already_loaded": True, "start_date": min(dates), "end_date": max(dates)}
    db.add_all([ProductionRecord(**record.model_dump(), is_sample=True) for record in records])
    db.commit()
    return {"loaded": len(records), "already_loaded": False, "start_date": min(dates), "end_date": max(dates)}

@app.get("/api/analytics/production/export.csv", tags=["Production Analytics"])
def export_production_analytics(start: date | None = None, end: date | None = None, source: Literal["entered", "sample", "all"] = "entered", line_name: str | None = None, product_name: str | None = None, db: Session = Depends(get_db)):
    end_date = end or date.today()
    start_date = start or (end_date - timedelta(days=29))
    if start_date > end_date:
        raise HTTPException(422, "Start date must be on or before end date")
    stmt = select(ProductionRecord).where(ProductionRecord.production_date >= start_date, ProductionRecord.production_date <= end_date)
    if source == "entered": stmt = stmt.where(ProductionRecord.is_sample.is_(False))
    elif source == "sample": stmt = stmt.where(ProductionRecord.is_sample.is_(True))
    if line_name: stmt = stmt.where(ProductionRecord.line_name == line_name)
    if product_name: stmt = stmt.where(ProductionRecord.product_name == product_name)
    rows = db.scalars(stmt.order_by(ProductionRecord.production_date, ProductionRecord.line_name, ProductionRecord.shift_name, ProductionRecord.product_name)).all()
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(["date", "line", "shift", "product", "planned_minutes", "downtime_minutes", "downtime_reason", "total_units", "rejected_units", "good_units", "ideal_cycle_seconds", "availability_pct", "performance_pct", "quality_pct", "oee_pct", "is_sample"])
    for row in rows:
        item = production_record_out(row)
        writer.writerow([item["production_date"], safe_csv_text(item["line_name"]), safe_csv_text(item["shift_name"]), safe_csv_text(item["product_name"]), item["planned_minutes"], item["downtime_minutes"], safe_csv_text(item["downtime_reason"]), item["total_units"], item["rejected_units"], item["good_units"], item["ideal_cycle_seconds"], item["availability_pct"], item["performance_pct"], item["quality_pct"], item["oee_pct"], item["is_sample"]])
    filename = f"industrialai-production-{source}-{start_date}-to-{end_date}.csv"
    return Response(content=output.getvalue(), media_type="text/csv; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="{filename}"'})

@app.get("/api/advisor/assessment", tags=["Digital Consulting"])
def get_advisor_assessment(
    start: date | None = None,
    end: date | None = None,
    source: Literal["entered", "sample"] = "entered",
    line_name: str | None = None,
    product_name: str | None = None,
    db: Session = Depends(get_db),
):
    """Apply a transparent rule to the exact Stage 5 scope and return report context."""
    end_date = end or date.today()
    start_date = start or (end_date - timedelta(days=29))
    if start_date > end_date:
        raise HTTPException(422, "Start date must be on or before end date")
    stmt = select(ProductionRecord).where(
        ProductionRecord.production_date >= start_date,
        ProductionRecord.production_date <= end_date,
        ProductionRecord.is_sample.is_(source == "sample"),
    )
    if line_name:
        stmt = stmt.where(ProductionRecord.line_name == line_name)
    if product_name:
        stmt = stmt.where(ProductionRecord.product_name == product_name)
    rows = db.scalars(stmt.order_by(ProductionRecord.production_date, ProductionRecord.id)).all()
    totals = production_metrics(rows)
    source_label = "synthetic demo data" if source == "sample" else "manually entered Stage 5 records"
    export_query = f"source={source}&start={start_date}&end={end_date}"
    if line_name:
        export_query += f"&line_name={line_name}"
    if product_name:
        export_query += f"&product_name={product_name}"
    snapshot = {
        "start_date": start_date,
        "end_date": end_date,
        "source": source,
        "data_source": source_label,
        "demo_data": source == "sample" or (len(rows) == 1 and rows[0].production_date == date(2026, 12, 18)
            and rows[0].line_name == "Test Bottle Line" and rows[0].shift_name == "Day"
            and rows[0].product_name == "500 mL PET Bottle" and rows[0].planned_minutes == 60
            and rows[0].downtime_minutes == 10 and rows[0].downtime_reason == "Equipment fault"
            and rows[0].total_units == 100 and rows[0].rejected_units == 20 and rows[0].ideal_cycle_seconds == 30),
        "max_recoverable_minutes": round(max((row.downtime_minutes for row in rows if row.downtime_reason.strip().casefold() == "equipment fault"), default=0), 2),
        "record_count": len(rows),
        "line_name": line_name,
        "product_name": product_name,
        "totals": totals,
        "recent_records": [production_record_out(row) for row in rows[-100:][::-1]],
        "source_summary_url": f"/api/analytics/production/export.csv?{export_query}",
    }
    return {
        "snapshot": snapshot,
        "recommendation": build_recommendation({**snapshot, "recent_records": [production_record_out(row) for row in rows]}),
        "assessment": ASSESSMENT,
    }

@app.post("/api/advisor/roi", tags=["Digital Consulting"])
def get_roi_scenarios(payload: ROIInput, db: Session = Depends(get_db)):
    stmt = select(ProductionRecord).where(
        ProductionRecord.production_date >= payload.start,
        ProductionRecord.production_date <= payload.end,
        ProductionRecord.is_sample.is_(payload.source == "sample"),
    )
    if payload.line_name:
        stmt = stmt.where(ProductionRecord.line_name == payload.line_name)
    if payload.product_name:
        stmt = stmt.where(ProductionRecord.product_name == payload.product_name)
    rows = db.scalars(stmt).all()
    maximum_recoverable = max(
        (row.downtime_minutes for row in rows if row.downtime_reason.strip().casefold() == "equipment fault"),
        default=0,
    )
    if maximum_recoverable <= 0:
        raise HTTPException(422, "The selected evidence has no recorded Equipment fault minutes to bound a savings scenario")
    if payload.recovered_minutes_per_shift > maximum_recoverable:
        raise HTTPException(422, "Recovered minutes cannot exceed the largest matching per-shift Equipment fault loss")
    assumptions = payload.model_dump(exclude={"start", "end", "source", "line_name", "product_name"})
    assumptions["maximum_recoverable_minutes"] = maximum_recoverable
    return calculate_roi(assumptions)
