"""Report generation and download endpoints."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.audit.service import log_event
from app.config import get_settings
from app.database.models import GeneratedReport, QueryResult
from app.reports.generator import generate_clinical_report

router = APIRouter(prefix="/api/reports", tags=["reports"])


class ReportCreateRequest(BaseModel):
    result_id: str | None = None
    report_type: str = "clinical"


@router.get("")
def list_reports(db: Session = Depends(get_db)):
    rows = db.query(GeneratedReport).order_by(GeneratedReport.created_at.desc()).limit(50).all()
    return [
        {
            "id": r.id,
            "report_type": r.report_type,
            "title": r.title,
            "status": r.status,
            "is_demo_data": r.is_demo_data,
            "created_at": r.created_at,
            "has_pdf": bool(r.pdf_path),
            "has_csv": bool(r.csv_path),
        }
        for r in rows
    ]


@router.post("")
def create_report(body: ReportCreateRequest, db: Session = Depends(get_db)):
    result = None
    if body.result_id:
        result = db.query(QueryResult).filter(QueryResult.id == body.result_id).first()
    else:
        result = db.query(QueryResult).order_by(QueryResult.created_at.desc()).first()
    if not result:
        raise HTTPException(status_code=404, detail="No clinical result available for reporting")

    payload = result.result_payload or {
        "query_version": "metformin_hba1c_v1",
        "query_description": "Approved metformin/HbA1c research question",
        "cohort_count": result.cohort_count,
        "total_patients_evaluated": result.total_patients_evaluated,
        "funnel": result.funnel,
        "exclusions": result.exclusions,
        "run_id": result.run_id,
        "execution_duration_ms": result.execution_duration_ms,
        "is_demo_data": result.is_demo_data,
    }
    settings = get_settings()
    paths = generate_clinical_report(
        payload,
        settings.data_dir / "reports",
        is_demo_data=result.is_demo_data,
    )
    data_label = "Synthetic Demo" if result.is_demo_data else "Official Coherent"
    report = GeneratedReport(
        report_type=body.report_type,
        title=f"Clinical Research Report — {data_label} (n={result.cohort_count})",
        status="ready",
        query_result_id=result.id,
        file_path=paths["json_path"],
        csv_path=paths["csv_path"],
        pdf_path=paths["pdf_path"],
        meta={
            "paths": paths,
            "cohort_count": result.cohort_count,
            "query_version": payload.get("query_version"),
            "run_id": result.run_id,
        },
        is_demo_data=result.is_demo_data,
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    log_event(
        db,
        "report_generated",
        resource_type="report",
        resource_id=report.id,
        details={"is_demo_data": report.is_demo_data},
    )
    return {
        "id": report.id,
        "status": report.status,
        "is_demo_data": report.is_demo_data,
        "csv_path": report.csv_path,
        "pdf_path": report.pdf_path,
    }


@router.get("/{report_id}")
def get_report(report_id: str, db: Session = Depends(get_db)):
    report = db.query(GeneratedReport).filter(GeneratedReport.id == report_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")
    return {
        "id": report.id,
        "report_type": report.report_type,
        "title": report.title,
        "status": report.status,
        "is_demo_data": report.is_demo_data,
        "created_at": report.created_at,
        "meta": report.meta,
    }


@router.get("/{report_id}/download")
def download_report(report_id: str, format: str = "pdf", db: Session = Depends(get_db)):
    report = db.query(GeneratedReport).filter(GeneratedReport.id == report_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")
    path = report.pdf_path if format == "pdf" else report.csv_path
    if not path or not Path(path).exists():
        raise HTTPException(status_code=404, detail="Report file missing")
    media = "application/pdf" if format == "pdf" else "text/csv"
    return FileResponse(path, media_type=media, filename=Path(path).name)
