"""Clinical research query endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.clinical.constants import QUERY_DESCRIPTION, QUERY_VERSION
from app.clinical.service import execute_approved_query
from app.database.models import QueryResult
from app.schemas.clinical import ClinicalQueryRequest, ClinicalQueryResponse, ClinicalResultOut

router = APIRouter(prefix="/api/clinical", tags=["clinical"])


@router.get("/question")
def research_question():
    return {
        "query_version": QUERY_VERSION,
        "question": QUERY_DESCRIPTION,
        "rules": [
            "T2D SNOMED 44054006",
            "Earliest metformin start",
            "Age >= 18 at first start",
            "HbA1c LOINC 4548-4",
            "Normalized HbA1c > 5.7%",
            "Observation calendar date strictly after first metformin date",
            "Distinct patient count",
        ],
    }


@router.post("/query", response_model=ClinicalQueryResponse)
def run_query(body: ClinicalQueryRequest | None = None, db: Session = Depends(get_db)):
    try:
        query, result, payload = execute_approved_query(
            db,
            criteria=body.criteria if body else None,
            source=(body.source if body else "manual"),
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    return ClinicalQueryResponse(
        query_id=query.id,
        result=ClinicalResultOut.model_validate(result),
        query_version=QUERY_VERSION,
        approved=True,
        message=(
            "SYNTHETIC DEMO DATA — not official hackathon results."
            if result.is_demo_data
            else "Verified result from Clinical Data Engine."
        ),
    )


@router.get("/results", response_model=list[ClinicalResultOut])
def list_results(db: Session = Depends(get_db)):
    rows = db.query(QueryResult).order_by(QueryResult.created_at.desc()).limit(50).all()
    return rows


@router.get("/results/{result_id}", response_model=ClinicalResultOut)
def get_result(result_id: str, db: Session = Depends(get_db)):
    row = db.query(QueryResult).filter(QueryResult.id == result_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Result not found")
    return row
