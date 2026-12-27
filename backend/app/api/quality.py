"""Data quality endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.database.models import DataQualityReport, Dataset

router = APIRouter(prefix="/api/quality", tags=["quality"])


@router.get("")
def list_quality(db: Session = Depends(get_db)):
    reports = db.query(DataQualityReport).order_by(DataQualityReport.created_at.desc()).limit(100).all()
    out = []
    for r in reports:
        ds = db.query(Dataset).filter(Dataset.id == r.dataset_id).first()
        out.append(
            {
                "id": r.id,
                "dataset_id": r.dataset_id,
                "dataset_type": ds.dataset_type if ds else None,
                "filename": ds.filename if ds else None,
                "summary": r.summary,
                "duplicates": r.duplicates,
                "invalid_dates": r.invalid_dates,
                "invalid_references": r.invalid_references,
                "unit_issues": r.unit_issues,
                "is_demo_data": ds.is_demo_data if ds else False,
                "created_at": r.created_at,
            }
        )
    return out


@router.get("/{report_id}")
def get_quality(report_id: str, db: Session = Depends(get_db)):
    # Allow lookup by report id OR dataset id
    report = db.query(DataQualityReport).filter(DataQualityReport.id == report_id).first()
    if not report:
        report = (
            db.query(DataQualityReport)
            .filter(DataQualityReport.dataset_id == report_id)
            .order_by(DataQualityReport.created_at.desc())
            .first()
        )
    if not report:
        raise HTTPException(status_code=404, detail="Quality report not found")
    ds = db.query(Dataset).filter(Dataset.id == report.dataset_id).first()
    return {
        "id": report.id,
        "dataset_id": report.dataset_id,
        "dataset_type": ds.dataset_type if ds else None,
        "summary": report.summary,
        "missing_values": report.missing_values,
        "duplicates": report.duplicates,
        "invalid_dates": report.invalid_dates,
        "invalid_references": report.invalid_references,
        "unit_issues": report.unit_issues,
        "column_profile": report.column_profile,
        "is_demo_data": ds.is_demo_data if ds else False,
        "created_at": report.created_at,
    }
