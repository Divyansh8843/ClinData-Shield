"""Production startup bootstrap — sample data, paths, stale file cleanup."""

from __future__ import annotations

import logging
from pathlib import Path

from sqlalchemy.orm import Session

from app.config import get_settings
from app.database.base import SessionLocal
from app.database.models import DataQualityReport, Dataset

logger = logging.getLogger("clindata.bootstrap")


def ensure_sample_csvs() -> Path:
    """Guarantee synthetic demo CSVs exist under DATA_DIRECTORY/sample."""
    settings = get_settings()
    sample_dir = settings.data_dir / "sample"
    required = ["patients.csv", "conditions.csv", "medications.csv", "observations.csv"]
    missing = [name for name in required if not (sample_dir / name).exists()]
    if not missing:
        return sample_dir

    fixture_dir = Path(__file__).resolve().parents[1] / "tests" / "fixtures"
    if all((fixture_dir / name).exists() for name in required):
        sample_dir.mkdir(parents=True, exist_ok=True)
        for name in required:
            (sample_dir / name).write_bytes((fixture_dir / name).read_bytes())
        (sample_dir / "README_SYNTHETIC_DEMO.txt").write_text(
            "SYNTHETIC DEMO DATA — NOT OFFICIAL HACKATHON DATASETS\n"
            "Expected cohort count for metformin_hba1c_v1 = 3.\n",
            encoding="utf-8",
        )
        logger.info("Copied bundled fixtures into %s", sample_dir)
        return sample_dir

    from scripts.generate_sample_data import build_rows, write_csv

    patients, conditions, medications, observations = build_rows()
    write_csv(sample_dir / "patients.csv", patients)
    write_csv(sample_dir / "conditions.csv", conditions)
    write_csv(sample_dir / "medications.csv", medications)
    write_csv(sample_dir / "observations.csv", observations)
    (sample_dir / "README_SYNTHETIC_DEMO.txt").write_text(
        "SYNTHETIC DEMO DATA — NOT OFFICIAL HACKATHON DATASETS\n"
        "Expected cohort count for metformin_hba1c_v1 = 3.\n",
        encoding="utf-8",
    )
    logger.info("Generated synthetic demo CSVs in %s", sample_dir)
    return sample_dir


def _delete_dataset_safely(session: Session, ds: Dataset) -> None:
    """Delete a dataset and its quality reports without nulling FK columns."""
    session.query(DataQualityReport).filter(DataQualityReport.dataset_id == ds.id).delete(
        synchronize_session=False
    )
    session.delete(ds)


def prune_missing_dataset_files(db: Session | None = None) -> int:
    """Remove dataset rows whose raw/processed files vanished (Render ephemeral disk)."""
    own_session = db is None
    session = db or SessionLocal()
    removed = 0
    try:
        rows = session.query(Dataset).all()
        for ds in rows:
            raw_ok = bool(ds.raw_path and Path(ds.raw_path).exists())
            processed_ok = bool(ds.processed_path and Path(ds.processed_path).exists())
            if not raw_ok and not processed_ok:
                _delete_dataset_safely(session, ds)
                removed += 1
            elif not raw_ok and ds.status != "missing_file":
                ds.status = "missing_file"
        session.commit()
        if removed:
            logger.warning("Pruned %s dataset rows with missing files", removed)
    except Exception:  # noqa: BLE001
        session.rollback()
        logger.exception("prune_missing_dataset_files failed (non-fatal)")
        return 0
    finally:
        if own_session:
            session.close()
    return removed


def clear_datasets(
    db: Session,
    *,
    mode: str = "all",
) -> dict[str, int | str]:
    """Clean slate: remove demo, official, or all datasets (+ linked quality reports).

    Also clears matching query results / generated reports so dashboard never mixes sources.
    Prefer this before Load Demo / Upload Official.
    """
    from app.database.models import GeneratedReport, QueryResult

    q = db.query(Dataset)
    if mode == "demo":
        q = q.filter(Dataset.is_demo_data.is_(True))
    elif mode == "official":
        q = q.filter(Dataset.is_demo_data.is_(False))
    elif mode != "all":
        raise ValueError("mode must be all|demo|official")

    rows = q.all()
    removed = 0
    for ds in rows:
        _delete_dataset_safely(db, ds)
        removed += 1

    if mode == "all":
        db.query(QueryResult).delete(synchronize_session=False)
        db.query(GeneratedReport).delete(synchronize_session=False)
    elif mode == "demo":
        db.query(QueryResult).filter(QueryResult.is_demo_data.is_(True)).delete(
            synchronize_session=False
        )
        db.query(GeneratedReport).filter(GeneratedReport.is_demo_data.is_(True)).delete(
            synchronize_session=False
        )
    else:
        db.query(QueryResult).filter(QueryResult.is_demo_data.is_(False)).delete(
            synchronize_session=False
        )
        db.query(GeneratedReport).filter(GeneratedReport.is_demo_data.is_(False)).delete(
            synchronize_session=False
        )

    db.commit()
    logger.info("clear_datasets mode=%s removed=%s", mode, removed)
    return {"removed": removed, "mode": mode}


def repair_orphaned_quality_reports() -> int:
    """Delete quality rows whose dataset_id is NULL or points at a missing dataset.

    Fixes Neon rows left half-updated by older prune logic that nulled FKs.
    """
    session = SessionLocal()
    try:
        existing_ids = {row[0] for row in session.query(Dataset.id).all()}
        reports = session.query(DataQualityReport).all()
        removed = 0
        for report in reports:
            if report.dataset_id is None or report.dataset_id not in existing_ids:
                session.delete(report)
                removed += 1
        if removed:
            session.commit()
            logger.warning("Removed %s orphaned data_quality_reports rows", removed)
        else:
            session.rollback()
        return removed
    except Exception:  # noqa: BLE001
        session.rollback()
        logger.exception("repair_orphaned_quality_reports failed (non-fatal)")
        return 0
    finally:
        session.close()


def recover_stale_running_runs() -> int:
    """Mark any processing runs left in 'running' state after a server restart as failed."""
    from datetime import datetime
    from app.database.models import ProcessingRun

    session = SessionLocal()
    try:
        stale = session.query(ProcessingRun).filter(ProcessingRun.status == "running").all()
        for run in stale:
            run.status = "failed"
            run.stage = "interrupted"
            run.error = "Interrupted by server restart"
            run.message = (
                "Interrupted by server restart (e.g. Render memory limit or redeploy). "
                "Please re-upload CSVs if missing and re-run the pipeline."
            )
            run.completed_at = datetime.utcnow()
        if stale:
            session.commit()
            logger.warning("Recovered %s stale running pipeline run(s)", len(stale))
        else:
            session.rollback()
        return len(stale)
    except Exception:  # noqa: BLE001
        session.rollback()
        logger.exception("recover_stale_running_runs failed (non-fatal)")
        return 0
    finally:
        session.close()


def bootstrap_runtime() -> None:
    settings = get_settings()
    settings.data_dir
    try:
        ensure_sample_csvs()
    except Exception:  # noqa: BLE001
        logger.exception("ensure_sample_csvs failed (non-fatal)")
    recover_stale_running_runs()
    repair_orphaned_quality_reports()
    prune_missing_dataset_files()
    logger.info(
        "Bootstrap complete data_dir=%s demo_mode=%s llm_available=%s",
        settings.data_dir,
        settings.demo_mode,
        settings.llm_available,
    )
