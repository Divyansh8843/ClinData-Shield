"""Production startup bootstrap — sample data, paths, stale file cleanup."""

from __future__ import annotations

import logging
from pathlib import Path

from sqlalchemy.orm import Session

from app.config import get_settings
from app.database.base import SessionLocal
from app.database.models import Dataset

logger = logging.getLogger("clindata.bootstrap")


def ensure_sample_csvs() -> Path:
    """Guarantee synthetic demo CSVs exist under DATA_DIRECTORY/sample."""
    settings = get_settings()
    sample_dir = settings.data_dir / "sample"
    required = ["patients.csv", "conditions.csv", "medications.csv", "observations.csv"]
    missing = [name for name in required if not (sample_dir / name).exists()]
    if not missing:
        return sample_dir

    # Prefer committed fixtures shipped with the backend package
    fixture_dir = Path(__file__).resolve().parents[1] / "tests" / "fixtures"
    if all((fixture_dir / name).exists() for name in required):
        sample_dir.mkdir(parents=True, exist_ok=True)
        for name in required:
            dest = sample_dir / name
            dest.write_bytes((fixture_dir / name).read_bytes())
        readme = sample_dir / "README_SYNTHETIC_DEMO.txt"
        readme.write_text(
            "SYNTHETIC DEMO DATA — NOT OFFICIAL HACKATHON DATASETS\n"
            "Expected cohort count for metformin_hba1c_v1 = 3.\n",
            encoding="utf-8",
        )
        logger.info("Copied bundled fixtures into %s", sample_dir)
        return sample_dir

    # Generate programmatically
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


def prune_missing_dataset_files(db: Session | None = None) -> int:
    """Mark/remove dataset rows whose raw files vanished (common on Render restarts)."""
    own_session = db is None
    session = db or SessionLocal()
    removed = 0
    try:
        rows = session.query(Dataset).all()
        for ds in rows:
            raw = Path(ds.raw_path) if ds.raw_path else None
            processed = Path(ds.processed_path) if ds.processed_path else None
            raw_ok = bool(raw and raw.exists())
            processed_ok = bool(processed and processed.exists())
            if not raw_ok and not processed_ok:
                session.delete(ds)
                removed += 1
            elif not raw_ok and ds.status != "missing_file":
                ds.status = "missing_file"
        session.commit()
        if removed:
            logger.warning("Pruned %s dataset rows with missing files", removed)
    finally:
        if own_session:
            session.close()
    return removed


def bootstrap_runtime() -> None:
    settings = get_settings()
    settings.data_dir  # create folders
    ensure_sample_csvs()
    prune_missing_dataset_files()
    logger.info(
        "Bootstrap complete data_dir=%s demo_mode=%s llm_available=%s",
        settings.data_dir,
        settings.demo_mode,
        settings.llm_available,
    )
