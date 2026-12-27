"""AI research assistant endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.ai.schemas import AIAskRequest, AIAskResponse
from app.ai.graph.workflow import run_research_workflow
from app.api.deps import get_db
from app.audit.service import log_event
from app.clinical.service import execute_approved_query
from app.config import get_settings
from app.database.models import DataQualityReport, QueryResult

router = APIRouter(prefix="/api/ai", tags=["ai"])

DATA_DICTIONARY = """
ClinData Shield datasets (Synthea-like):
patients: Id, BIRTHDATE, DEATHDATE, demographics
conditions: START, STOP, PATIENT, ENCOUNTER, CODE, DESCRIPTION
medications: START, STOP, PATIENT, CODE, DESCRIPTION, ...
observations: DATE, PATIENT, CODE, DESCRIPTION, VALUE, UNITS, TYPE
Clinical codes: T2D SNOMED 44054006; HbA1c LOINC 4548-4; metformin via description/RxNorm.
"""


@router.post("/ask", response_model=AIAskResponse)
def ask(body: AIAskRequest, db: Session = Depends(get_db)):
    settings = get_settings()
    quality_json = None
    existing_result = None

    if body.quality_report_id:
        report = db.query(DataQualityReport).filter(DataQualityReport.id == body.quality_report_id).first()
        if report:
            quality_json = {
                "summary": report.summary,
                "missing_values": report.missing_values,
                "duplicates": report.duplicates,
                "invalid_dates": report.invalid_dates,
                "invalid_references": report.invalid_references,
                "unit_issues": report.unit_issues,
            }

    if body.result_id:
        row = db.query(QueryResult).filter(QueryResult.id == body.result_id).first()
        if row:
            existing_result = row.result_payload or {
                "cohort_count": row.cohort_count,
                "funnel": row.funnel,
                "exclusions": row.exclusions,
                "is_demo_data": row.is_demo_data,
                "run_id": row.run_id,
                "query_version": "metformin_hba1c_v1",
            }

    def _execute():
        _, _, payload = execute_approved_query(db, source="ai")
        return payload

    execute_fn = None
    if body.mode == "research":
        execute_fn = _execute

    try:
        state = run_research_workflow(
            body.question,
            execute_fn=execute_fn,
            mode=body.mode,
            quality_json=quality_json,
            docs=DATA_DICTIONARY,
            existing_result=existing_result,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        # Clinical engine can still be used without AI
        if body.mode == "research":
            try:
                _, _, payload = execute_approved_query(db, source="ai_fallback")
                return AIAskResponse(
                    answer=(
                        "LLM provider unavailable. Ran the approved clinical query via the "
                        f"deterministic engine.\n\nVerified cohort count: {payload['cohort_count']}"
                    ),
                    criteria=None,
                    approved=True,
                    executed=True,
                    result=payload,
                    llm_available=False,
                    used_fallback=True,
                    is_demo_data=bool(payload.get("is_demo_data")),
                )
            except Exception as inner:  # noqa: BLE001
                raise HTTPException(status_code=400, detail=str(inner)) from inner
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    log_event(
        db,
        "ai_ask",
        resource_type="ai",
        details={
            "mode": body.mode,
            "approved": state.get("approved"),
            "used_fallback": state.get("used_fallback"),
            "llm_available": settings.llm_available,
        },
    )

    from app.ai.schemas import ExtractedCriteria

    criteria = None
    if state.get("criteria"):
        criteria = ExtractedCriteria.model_validate(state["criteria"])

    return AIAskResponse(
        answer=state.get("answer") or "",
        criteria=criteria,
        approved=bool(state.get("approved")),
        executed=bool(state.get("result")),
        result=state.get("result"),
        llm_available=settings.llm_available,
        used_fallback=bool(state.get("used_fallback")),
        is_demo_data=bool(state.get("is_demo_data")),
    )


@router.post("/explain", response_model=AIAskResponse)
def explain(body: AIAskRequest, db: Session = Depends(get_db)):
    body.mode = "explain"
    if not body.result_id:
        latest = db.query(QueryResult).order_by(QueryResult.created_at.desc()).first()
        if not latest:
            raise HTTPException(status_code=404, detail="No clinical results available to explain")
        body.result_id = latest.id
        body.question = body.question or "Explain the latest verified clinical result"
    return ask(body, db)
