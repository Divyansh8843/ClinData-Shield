"""Dataset upload and management endpoints."""

from __future__ import annotations

import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.audit.service import log_event
from app.config import get_settings
from app.database.models import DataQualityReport, Dataset
from app.ingestion.loader import inspect_csv, save_upload
from app.ingestion.schema_map import detect_dataset_type
from app.processing.pipeline import load_coherent_datasets, load_sample_datasets
from app.schemas.datasets import DatasetOut, DatasetProfileOut
from app.validation.profiler import profile_dataset

router = APIRouter(prefix="/api/datasets", tags=["datasets"])


@router.get("", response_model=list[DatasetOut])
def list_datasets(db: Session = Depends(get_db)) -> list[Dataset]:
    return db.query(Dataset).order_by(Dataset.created_at.desc()).all()


@router.post("/upload", response_model=list[DatasetOut])
async def upload_datasets(
    files: list[UploadFile] = File(...),
    db: Session = Depends(get_db),
) -> list[Dataset]:
    settings = get_settings()
    created: list[Dataset] = []
    batch = uuid.uuid4().hex[:8]
    raw_dir = settings.data_dir / "raw" / batch
    raw_dir.mkdir(parents=True, exist_ok=True)

    for upload in files:
        if not upload.filename or not upload.filename.lower().endswith(".csv"):
            raise HTTPException(status_code=400, detail=f"Only CSV files are supported: {upload.filename}")
        content = await upload.read()
        max_bytes = settings.max_upload_mb * 1024 * 1024
        if len(content) > max_bytes:
            raise HTTPException(status_code=400, detail=f"File too large: {upload.filename}")
        dest = raw_dir / Path(upload.filename).name
        save_upload(content, dest)
        meta = inspect_csv(dest)
        dtype = meta["dataset_type"] or detect_dataset_type(upload.filename, meta["columns"])
        if not dtype:
            raise HTTPException(status_code=400, detail=f"Unable to identify dataset type for {upload.filename}")
        if meta["schema_errors"]:
            # Still accept but mark validation warning in schema_json
            pass
        ds = Dataset(
            filename=upload.filename,
            dataset_type=dtype,
            status="uploaded",
            record_count=meta["record_count"],
            file_size_bytes=meta["file_size_bytes"],
            fingerprint=meta["fingerprint"],
            raw_path=str(dest),
            schema_json={"columns": meta["columns"], "errors": meta["schema_errors"], "preview": meta["preview"]},
            is_demo_data=False,
        )
        db.add(ds)
        created.append(ds)

    db.commit()
    for ds in created:
        db.refresh(ds)
    log_event(
        db,
        "datasets_uploaded",
        resource_type="dataset",
        details={"count": len(created), "types": [d.dataset_type for d in created]},
    )
    return created


@router.post("/load-demo", response_model=list[DatasetOut])
def load_demo(db: Session = Depends(get_db)) -> list[Dataset]:
    return load_sample_datasets(db)


@router.post("/load-coherent", response_model=list[DatasetOut])
def load_coherent(db: Session = Depends(get_db)) -> list[Dataset]:
    try:
        return load_coherent_datasets(db)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/{dataset_id}", response_model=DatasetOut)
def get_dataset(dataset_id: str, db: Session = Depends(get_db)) -> Dataset:
    ds = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found")
    return ds


@router.get("/{dataset_id}/profile", response_model=DatasetProfileOut)
def get_profile(dataset_id: str, db: Session = Depends(get_db)) -> DatasetProfileOut:
    ds = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    if not ds:
        raise HTTPException(status_code=404, detail="Dataset not found")
    report = (
        db.query(DataQualityReport)
        .filter(DataQualityReport.dataset_id == dataset_id)
        .order_by(DataQualityReport.created_at.desc())
        .first()
    )
    if report:
        profile = {
            "summary": report.summary,
            "missing_values": report.missing_values,
            "duplicates": report.duplicates,
            "invalid_dates": report.invalid_dates,
            "invalid_references": report.invalid_references,
            "unit_issues": report.unit_issues,
            "column_profile": report.column_profile,
        }
    else:
        patients = (
            db.query(Dataset)
            .filter(Dataset.dataset_type == "patients")
            .order_by(Dataset.created_at.desc())
            .first()
        )
        patients_path = Path(patients.raw_path) if patients and patients.raw_path else None
        if not ds.raw_path:
            raise HTTPException(status_code=400, detail="Dataset file missing")
        profile = profile_dataset(Path(ds.raw_path), ds.dataset_type, patients_path)
    return DatasetProfileOut(dataset_id=ds.id, profile=profile, is_demo_data=ds.is_demo_data)
