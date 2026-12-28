"""Dataset processing pipeline orchestration."""

from __future__ import annotations

import gc
import shutil
from datetime import datetime
from pathlib import Path

from sqlalchemy.orm import Session

from app.audit.service import log_event
from app.config import get_settings
from app.database.models import DataQualityReport, Dataset, ProcessingRun
from app.ingestion.loader import inspect_csv, read_csv, write_parquet
from app.privacy.pseudonymize import pseudonymize_file
from app.validation.profiler import profile_dataset


def run_pipeline(db: Session, dataset_ids: list[str] | None = None) -> ProcessingRun:
    settings = get_settings()
    data_dir = settings.data_dir

    run = ProcessingRun(
        status="running",
        stage="starting",
        progress_pct=0,
        started_at=datetime.utcnow(),
        dataset_ids=dataset_ids or [],
    )
    db.add(run)
    db.commit()
    db.refresh(run)

    try:
        query = db.query(Dataset).filter(Dataset.status != "missing_file")
        if dataset_ids:
            query = query.filter(Dataset.id.in_(dataset_ids))
        datasets = query.order_by(Dataset.created_at.asc()).all()
        if not datasets:
            raise ValueError("No datasets available to process")

        demo_flags = {bool(ds.is_demo_data) for ds in datasets}
        if len(demo_flags) > 1:
            raise ValueError(
                "Mixed demo and official datasets detected. "
                "Use Clear All, then Load Demo OR upload official CSVs — never both."
            )

        # Prefer latest of each type when duplicates exist
        by_type: dict[str, Dataset] = {}
        for ds in datasets:
            by_type[ds.dataset_type] = ds
        datasets = list(by_type.values())

        patients_ds = by_type.get("patients")
        patients_path = Path(patients_ds.raw_path) if patients_ds and patients_ds.raw_path else None

        total = len(datasets)
        for idx, ds in enumerate(datasets):
            run.stage = f"processing_{ds.dataset_type}"
            run.progress_pct = int((idx / total) * 80)
            run.message = f"Processing {ds.filename}"
            db.commit()

            raw = Path(ds.raw_path) if ds.raw_path else None
            if not raw or not raw.exists():
                ds.status = "error"
                db.commit()
                continue

            profile = profile_dataset(raw, ds.dataset_type, patients_path)
            report = DataQualityReport(
                dataset_id=ds.id,
                processing_run_id=run.id,
                summary=profile["summary"],
                missing_values=profile["missing_values"],
                duplicates=profile["duplicates"],
                invalid_dates=profile["invalid_dates"],
                invalid_references=profile["invalid_references"],
                unit_issues=profile["unit_issues"],
                column_profile=profile["column_profile"],
            )
            db.add(report)

            processed_dir = data_dir / "processed" / run.id
            parquet_path = processed_dir / f"{ds.dataset_type}.parquet"
            # Stream-pseudonymize directly from CSV to Parquet (low peak RAM for large observations.csv)
            pseudonymize_file(raw, parquet_path, ds.dataset_type)

            ds.processed_path = str(parquet_path)
            ds.record_count = profile["record_count"]
            ds.schema_json = {
                "columns": [c["name"] for c in profile["column_profile"]],
                "preview": profile.get("preview", [])[:10],
            }
            ds.status = "processed"
            ds.is_demo_data = ds.is_demo_data or "sample" in str(raw).replace("\\", "/").lower()
            run.is_demo_data = run.is_demo_data or ds.is_demo_data
            db.commit()
            del profile
            gc.collect()

        run.status = "completed"
        run.stage = "done"
        run.progress_pct = 100
        run.message = "Processing completed"
        run.completed_at = datetime.utcnow()
        if run.started_at:
            run.duration_ms = int((run.completed_at - run.started_at).total_seconds() * 1000)
        db.commit()

        log_event(
            db,
            "pipeline_completed",
            resource_type="processing_run",
            resource_id=run.id,
            details={"dataset_count": len(datasets), "is_demo_data": run.is_demo_data},
        )
        return run
    except Exception as exc:  # noqa: BLE001
        run.status = "failed"
        run.stage = "error"
        run.error = str(exc)
        run.message = str(exc)
        run.completed_at = datetime.utcnow()
        db.commit()
        log_event(
            db,
            "pipeline_failed",
            resource_type="processing_run",
            resource_id=run.id,
            details={"error": str(exc)},
        )
        raise


def _register_dataset_files(
    db: Session,
    source_dir: Path,
    *,
    raw_subdir: str,
    is_demo_data: bool,
    event_type: str,
    copy_files: bool = True,
) -> list[Dataset]:
    settings = get_settings()
    created: list[Dataset] = []
    mapping = {
        "patients.csv": "patients",
        "conditions.csv": "conditions",
        "medications.csv": "medications",
        "observations.csv": "observations",
    }
    raw_dir = settings.data_dir / "raw" / raw_subdir
    raw_dir.mkdir(parents=True, exist_ok=True)

    for filename, dtype in mapping.items():
        src = source_dir / filename
        if not src.exists():
            continue
        if copy_files:
            dest = raw_dir / filename
            if not dest.exists() or dest.stat().st_size != src.stat().st_size:
                shutil.copy2(src, dest)
            file_path = dest
        else:
            # Official large CSVs: reference in place (no multi-hundred-MB copy)
            file_path = src.resolve()

        meta = inspect_csv(file_path)
        ds = Dataset(
            filename=filename,
            dataset_type=dtype,
            status="uploaded",
            record_count=meta["record_count"],
            file_size_bytes=meta["file_size_bytes"],
            fingerprint=meta["fingerprint"],
            raw_path=str(file_path),
            schema_json={"columns": meta["columns"], "errors": meta["schema_errors"]},
            is_demo_data=is_demo_data,
        )
        db.add(ds)
        created.append(ds)
    db.commit()
    for ds in created:
        db.refresh(ds)
    log_event(
        db,
        event_type,
        resource_type="dataset",
        details={
            "count": len(created),
            "is_demo_data": is_demo_data,
            "source_dir": str(source_dir),
            "copy_files": copy_files,
        },
    )
    return created


def resolve_coherent_dir() -> Path | None:
    settings = get_settings()
    root = Path(__file__).resolve().parents[3]  # repo root from backend/app/processing
    candidates = [
        root / "coherent-clinical-data-csv",
        Path(settings.data_directory).resolve().parent / "coherent-clinical-data-csv",
        Path.cwd() / "coherent-clinical-data-csv",
        Path.cwd().parent / "coherent-clinical-data-csv",
        settings.data_dir / "coherent",
    ]
    for path in candidates:
        if (path / "patients.csv").exists() and (path / "observations.csv").exists():
            return path.resolve()
    return None


def load_sample_datasets(db: Session) -> list[Dataset]:
    """Load clearly labeled synthetic demo datasets from data/sample.

    Always regenerates/ensures sample files exist so production (Render) works
    even when data/sample was not committed to git.
    """
    from app.bootstrap import ensure_sample_csvs

    sample_dir = ensure_sample_csvs()
    created = _register_dataset_files(
        db,
        sample_dir,
        raw_subdir="demo",
        is_demo_data=True,
        event_type="demo_datasets_loaded",
        copy_files=True,
    )
    if not created:
        raise FileNotFoundError(
            "Demo datasets could not be created. Check DATA_DIRECTORY write permissions."
        )
    return created


def load_coherent_datasets(db: Session) -> list[Dataset]:
    """Load official coherent CSV folder if present (not demo data).

    On Render/Vercel hosts the large coherent folder is usually absent — users
    should upload the four CSVs via drag-and-drop instead.
    """
    source = resolve_coherent_dir()
    if source is None:
        raise FileNotFoundError(
            "Official coherent CSV folder not found on this server. "
            "In production, use Upload CSV / drag-and-drop for patients.csv, "
            "conditions.csv, medications.csv, and observations.csv from your local "
            "coherent-clinical-data-csv folder. "
            "(Load Official only works when that folder is mounted on the host.)"
        )
    return _register_dataset_files(
        db,
        source,
        raw_subdir="coherent",
        is_demo_data=False,
        event_type="coherent_datasets_loaded",
        copy_files=False,
    )
