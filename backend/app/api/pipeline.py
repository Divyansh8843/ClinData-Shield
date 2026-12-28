"""Processing pipeline endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.database.models import ProcessingRun
from app.processing.pipeline import run_pipeline

router = APIRouter(prefix="/api/pipeline", tags=["pipeline"])


class PipelineRunRequest(BaseModel):
    dataset_ids: list[str] | None = None


@router.post("/run")
def start_pipeline(body: PipelineRunRequest | None = None, db: Session = Depends(get_db)):
    try:
        run = run_pipeline(db, dataset_ids=(body.dataset_ids if body else None))
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {
        "id": run.id,
        "status": run.status,
        "stage": run.stage,
        "progress_pct": run.progress_pct,
        "message": run.message,
        "is_demo_data": run.is_demo_data,
        "duration_ms": run.duration_ms,
    }


@router.get("/{run_id}/status")
def pipeline_status(run_id: str, db: Session = Depends(get_db)):
    run = db.query(ProcessingRun).filter(ProcessingRun.id == run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail="Processing run not found")
    return {
        "id": run.id,
        "status": run.status,
        "stage": run.stage,
        "progress_pct": run.progress_pct,
        "message": run.message,
        "error": run.error,
        "is_demo_data": run.is_demo_data,
        "duration_ms": run.duration_ms,
        "started_at": run.started_at,
        "completed_at": run.completed_at,
    }


@router.get("")
def list_runs(db: Session = Depends(get_db)):
    runs = db.query(ProcessingRun).order_by(ProcessingRun.created_at.desc()).limit(50).all()
    return [
        {
            "id": r.id,
            "status": r.status,
            "stage": r.stage,
            "progress_pct": r.progress_pct,
            "message": r.message,
            "error": r.error,
            "is_demo_data": r.is_demo_data,
            "duration_ms": r.duration_ms,
            "created_at": r.created_at,
        }
        for r in runs
    ]
