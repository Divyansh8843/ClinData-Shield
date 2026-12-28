"""Clinical query persistence and dataset path resolution."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from app.audit.service import log_event
from app.clinical.constants import QUERY_NAME, QUERY_VERSION
from app.clinical.engine import ClinicalEngine
from app.database.models import ClinicalQuery, Dataset, QueryResult
from app.schemas.clinical import ClinicalCriteria


def _latest_usable_dataset(db: Session, dtype: str) -> Dataset | None:
    """Return newest dataset of a type whose file still exists on disk."""
    candidates = (
        db.query(Dataset)
        .filter(
            Dataset.dataset_type == dtype,
            Dataset.status.in_(["processed", "uploaded"]),
        )
        .order_by(Dataset.updated_at.desc())
        .all()
    )
    for ds in candidates:
        processed_ok = bool(ds.processed_path and Path(ds.processed_path).exists())
        raw_ok = bool(ds.raw_path and Path(ds.raw_path).exists())
        if processed_ok or raw_ok:
            return ds
        ds.status = "missing_file"
    db.commit()
    return None


def resolve_dataset_paths(db: Session) -> tuple[dict[str, Path], bool]:
    """Resolve latest usable file per dataset type.

    Prefers processed parquet when present; otherwise uses uploaded raw CSV.
    Official coherent data can be queried directly from raw paths.
    """
    paths: dict[str, Path] = {}
    flags: list[bool] = []
    for dtype in ("patients", "conditions", "medications", "observations"):
        ds = _latest_usable_dataset(db, dtype)
        if not ds:
            raise ValueError(
                f"Missing required dataset type: {dtype}. "
                "Upload the four CSVs or click Load Demo, then try again."
            )
        path = Path(ds.processed_path) if ds.processed_path and Path(ds.processed_path).exists() else None
        if path is None:
            path = Path(ds.raw_path) if ds.raw_path else None
        if path is None or not path.exists():
            raise ValueError(
                f"No usable file for dataset type: {dtype}. "
                "Files may have been lost after a server restart — please re-upload."
            )
        paths[dtype] = path
        flags.append(bool(ds.is_demo_data))

    if flags and any(flags) and not all(flags):
        raise ValueError(
            "Mixed demo and official datasets detected. Load only one source before running the query."
        )
    return paths, any(flags)


def execute_approved_query(
    db: Session,
    *,
    criteria: ClinicalCriteria | None = None,
    source: str = "manual",
) -> tuple[ClinicalQuery, QueryResult, dict[str, Any]]:
    if criteria is None:
        criteria = ClinicalCriteria()

    approved = ClinicalCriteria()
    if criteria.model_dump() != approved.model_dump():
        raise ValueError(
            "Unsupported criteria. Only the approved metformin/HbA1c template can be executed."
        )

    paths, is_demo = resolve_dataset_paths(db)
    engine_result = ClinicalEngine().run_metformin_hba1c_query(
        paths["patients"],
        paths["conditions"],
        paths["medications"],
        paths["observations"],
        is_demo_data=is_demo,
    )

    query = ClinicalQuery(
        query_version=QUERY_VERSION,
        query_name=QUERY_NAME,
        criteria=criteria.model_dump(),
        source=source,
    )
    db.add(query)
    db.commit()
    db.refresh(query)

    result = QueryResult(
        query_id=query.id,
        run_id=engine_result["run_id"],
        cohort_count=engine_result["cohort_count"],
        total_patients_evaluated=engine_result["total_patients_evaluated"],
        funnel=engine_result["funnel"],
        exclusions=engine_result["exclusions"],
        warnings=engine_result["data_quality_warnings"],
        dataset_fingerprints=engine_result["dataset_fingerprints"],
        execution_duration_ms=engine_result["execution_duration_ms"],
        is_demo_data=is_demo,
        result_payload=engine_result,
    )
    db.add(result)
    db.commit()
    db.refresh(result)

    log_event(
        db,
        "clinical_query_executed",
        resource_type="query_result",
        resource_id=result.id,
        details={
            "cohort_count": result.cohort_count,
            "query_version": QUERY_VERSION,
            "is_demo_data": is_demo,
            "source": source,
        },
    )
    return query, result, engine_result
