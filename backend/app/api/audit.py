"""Audit and privacy endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.database.models import AuditLog, Dataset, ProcessingRun, QueryResult

router = APIRouter(prefix="/api/audit", tags=["audit"])


@router.get("")
def list_audit(db: Session = Depends(get_db), limit: int = 100):
    rows = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit).all()
    return [
        {
            "id": r.id,
            "event_type": r.event_type,
            "actor": r.actor,
            "resource_type": r.resource_type,
            "resource_id": r.resource_id,
            "details": r.details,
            "created_at": r.created_at,
        }
        for r in rows
    ]


@router.get("/privacy-status")
def privacy_status(db: Session = Depends(get_db)):
    processed = db.query(Dataset).filter(Dataset.status == "processed").count()
    total = db.query(Dataset).count()
    runs = db.query(ProcessingRun).count()
    queries = db.query(QueryResult).count()
    return {
        "pseudonymization": "HMAC-SHA256 consistent pseudonyms applied during processing",
        "note": "Pseudonymization is not anonymization. Residual re-identification risk remains.",
        "datasets_total": total,
        "datasets_processed": processed,
        "processing_runs": runs,
        "clinical_query_results": queries,
        "raw_identifiers_logged": False,
        "patient_level_reports": False,
    }
