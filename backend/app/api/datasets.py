"""Dataset upload and management endpoints."""

from __future__ import annotations

import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.audit.service import log_event
from app.bootstrap import clear_datasets, prune_missing_dataset_files
from app.config import get_settings
from app.database.models import DataQualityReport, Dataset
from app.ingestion.loader import inspect_csv
from app.ingestion.schema_map import detect_dataset_type
from app.processing.pipeline import (
    load_coherent_datasets,
    load_sample_datasets,
    resolve_coherent_dir,
)
from app.schemas.datasets import DatasetOut, DatasetProfileOut
from app.validation.profiler import profile_dataset

router = APIRouter(prefix="/api/datasets", tags=["datasets"])


@router.get("", response_model=list[DatasetOut])
def list_datasets(db: Session = Depends(get_db)) -> list[Dataset]:
    # Drop stale rows whose files were lost after host restart (Render ephemeral disk)
    prune_missing_dataset_files(db)
    return (
        db.query(Dataset)
        .filter(Dataset.status != "missing_file")
        .order_by(Dataset.created_at.desc())
        .all()
    )


@router.post("/upload", response_model=list[DatasetOut])
async def upload_datasets(
    files: list[UploadFile] = File(...),
    db: Session = Depends(get_db),
) -> list[Dataset]:
    """Upload official CSVs. Clears any demo datasets first (no Demo+Official mix)."""
    if not files:
        raise HTTPException(status_code=400, detail="No files uploaded")

    # Uploads are always treated as official — wipe demo (+ prior uploads) for a clean slate
    clear_datasets(db, mode="all")

    settings = get_settings()
    created: list[Dataset] = []
    batch = uuid.uuid4().hex[:8]
    raw_dir = settings.data_dir / "raw" / batch
    raw_dir.mkdir(parents=True, exist_ok=True)
    max_bytes = settings.max_upload_mb * 1024 * 1024

    for upload in files:
        if not upload.filename or not upload.filename.lower().endswith(".csv"):
            raise HTTPException(
                status_code=400,
                detail=f"Only CSV files are supported: {upload.filename}",
            )

        safe_name = Path(upload.filename).name
        dest = (raw_dir / safe_name).resolve()
        # Prevent path traversal
        if not str(dest).startswith(str(raw_dir.resolve())):
            raise HTTPException(status_code=400, detail="Invalid filename")

        size = 0
        try:
            with dest.open("wb") as out:
                while True:
                    chunk = await upload.read(1024 * 1024)
                    if not chunk:
                        break
                    size += len(chunk)
                    if size > max_bytes:
                        out.close()
                        dest.unlink(missing_ok=True)
                        raise HTTPException(
                            status_code=400,
                            detail=(
                                f"File too large: {upload.filename} "
                                f"(max {settings.max_upload_mb} MB)"
                            ),
                        )
                    out.write(chunk)
        finally:
            await upload.close()

        try:
            meta = inspect_csv(dest)
        except Exception as exc:  # noqa: BLE001
            dest.unlink(missing_ok=True)
            raise HTTPException(
                status_code=400,
                detail=f"Unable to read CSV {upload.filename}: {exc}",
            ) from exc

        dtype = meta["dataset_type"] or detect_dataset_type(safe_name, meta["columns"])
        if not dtype:
            dest.unlink(missing_ok=True)
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Unable to identify dataset type for {upload.filename}. "
                    "Expected patients/conditions/medications/observations schema."
                ),
            )

        ds = Dataset(
            filename=safe_name,
            dataset_type=dtype,
            status="uploaded",
            record_count=meta["record_count"],
            file_size_bytes=meta["file_size_bytes"],
            fingerprint=meta["fingerprint"],
            raw_path=str(dest),
            schema_json={
                "columns": meta["columns"],
                "errors": meta["schema_errors"],
                "preview": meta["preview"],
            },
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
    """Load synthetic demo CSVs after wiping any existing datasets (clean slate)."""
    clear_datasets(db, mode="all")
    try:
        created = load_sample_datasets(db)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    if not created:
        raise HTTPException(
            status_code=500,
            detail="Demo load produced no datasets. Check server DATA_DIRECTORY permissions.",
        )
    return created


@router.post("/load-coherent", response_model=list[DatasetOut])
def load_coherent(db: Session = Depends(get_db)) -> list[Dataset]:
    """Load official coherent folder when present on the host.

    Never clears existing uploads before verifying the folder exists — on Render
    the folder is usually absent; users should Upload Official CSVs instead.
    If four official datasets are already uploaded, return them as-is.
    """
    existing_official = (
        db.query(Dataset)
        .filter(Dataset.is_demo_data.is_(False), Dataset.status != "missing_file")
        .all()
    )
    types = {d.dataset_type for d in existing_official}
    required = {"patients", "conditions", "medications", "observations"}
    if required.issubset(types):
        # Prefer newest of each type
        by_type: dict[str, Dataset] = {}
        for ds in sorted(existing_official, key=lambda d: d.created_at or d.id):
            by_type[ds.dataset_type] = ds
        return [by_type[t] for t in ("patients", "conditions", "medications", "observations")]

    if resolve_coherent_dir() is None:
        raise HTTPException(
            status_code=404,
            detail=(
                "Official coherent folder is not on this server. "
                "Upload patients.csv, conditions.csv, medications.csv, and observations.csv "
                "with Upload Official / drag-and-drop, then click Process Pipeline."
            ),
        )

    clear_datasets(db, mode="all")
    try:
        return load_coherent_datasets(db)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/clear")
def clear_all_datasets(
    mode: str = Query("all", pattern="^(all|demo|official)$"),
    db: Session = Depends(get_db),
):
    """Clean slate: remove datasets (all|demo|official) and related results/reports."""
    result = clear_datasets(db, mode=mode)
    log_event(
        db,
        "datasets_cleared",
        resource_type="dataset",
        details=result,
    )
    return result


@router.delete("/stale")
def clear_stale(db: Session = Depends(get_db)):
    removed = prune_missing_dataset_files(db)
    return {"removed": removed}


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
        preview_rows = []
        if isinstance(ds.schema_json, dict) and isinstance(ds.schema_json.get("preview"), list):
            preview_rows = ds.schema_json["preview"][:10]
        elif ds.raw_path and Path(ds.raw_path).exists():
            try:
                import polars as pl

                preview_rows = (
                    pl.read_csv(
                        Path(ds.raw_path),
                        n_rows=10,
                        infer_schema_length=0,
                        ignore_errors=True,
                    ).to_dicts()
                )
            except Exception:  # noqa: BLE001
                preview_rows = []
        col_profile = report.column_profile if isinstance(report.column_profile, list) else []
        profile = {
            "dataset_type": ds.dataset_type,
            "record_count": ds.record_count,
            "column_count": len(col_profile),
            "summary": report.summary,
            "missing_values": report.missing_values,
            "duplicates": report.duplicates,
            "invalid_dates": report.invalid_dates,
            "invalid_references": report.invalid_references,
            "unit_issues": report.unit_issues,
            "column_profile": col_profile,
            "preview": preview_rows,
        }
        return DatasetProfileOut(dataset_id=ds.id, profile=profile, is_demo_data=ds.is_demo_data)

    if not ds.raw_path or not Path(ds.raw_path).exists():
        ds.status = "missing_file"
        db.commit()
        raise HTTPException(
            status_code=404,
            detail=(
                "Dataset file is missing on the server disk (common after Render restarts). "
                "Re-upload the CSV or click Load Demo again."
            ),
        )

    patients = (
        db.query(Dataset)
        .filter(Dataset.dataset_type == "patients", Dataset.status != "missing_file")
        .order_by(Dataset.created_at.desc())
        .first()
    )
    patients_path = (
        Path(patients.raw_path)
        if patients and patients.raw_path and Path(patients.raw_path).exists()
        else None
    )
    try:
        profile = profile_dataset(Path(ds.raw_path), ds.dataset_type, patients_path)
    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=404,
            detail="Dataset file not found. Re-upload the CSV files.",
        ) from exc
    return DatasetProfileOut(dataset_id=ds.id, profile=profile, is_demo_data=ds.is_demo_data)
