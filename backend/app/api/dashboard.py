"""Dashboard summary endpoint — all metrics from real backend data."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.database.models import (
    AuditLog,
    DataQualityReport,
    Dataset,
    GeneratedReport,
    ProcessingRun,
    QueryResult,
)

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("/summary")
def summary(db: Session = Depends(get_db)):
    datasets = db.query(Dataset).all()
    total_records = sum(d.record_count or 0 for d in datasets)
    latest_result = db.query(QueryResult).order_by(QueryResult.created_at.desc()).first()
    latest_run = db.query(ProcessingRun).order_by(ProcessingRun.created_at.desc()).first()
    quality_reports = db.query(DataQualityReport).count()
    recent_results = (
        db.query(QueryResult).order_by(QueryResult.created_at.desc()).limit(5).all()
    )
    distribution = (
        db.query(Dataset.dataset_type, func.sum(Dataset.record_count))
        .group_by(Dataset.dataset_type)
        .all()
    )
    warnings = 0
    for r in db.query(DataQualityReport).all():
        if r.summary and isinstance(r.summary, dict):
            warnings += int(r.summary.get("warning_count", 0)) + int(r.summary.get("error_count", 0))

    return {
        "total_datasets": len(datasets),
        "total_records_processed": total_records,
        "validation_status": "ready" if quality_reports else "pending",
        "quality_report_count": quality_reports,
        "quality_issue_count": warnings,
        "latest_cohort_count": latest_result.cohort_count if latest_result else None,
        "latest_result_is_demo": latest_result.is_demo_data if latest_result else None,
        "latest_processing_status": latest_run.status if latest_run else None,
        "reports_count": db.query(GeneratedReport).count(),
        "audit_events": db.query(AuditLog).count(),
        "dataset_distribution": [
            {"dataset_type": dtype, "record_count": int(count or 0)} for dtype, count in distribution
        ],
        "recent_research_runs": [
            {
                "id": r.id,
                "cohort_count": r.cohort_count,
                "is_demo_data": r.is_demo_data,
                "created_at": r.created_at,
                "duration_ms": r.execution_duration_ms,
            }
            for r in recent_results
        ],
        "datasets": [
            {
                "id": d.id,
                "filename": d.filename,
                "dataset_type": d.dataset_type,
                "status": d.status,
                "record_count": d.record_count,
                "is_demo_data": d.is_demo_data,
            }
            for d in datasets
        ],
    }
