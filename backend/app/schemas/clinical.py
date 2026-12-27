"""Clinical query schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.schemas.common import ORMModel


class ClinicalCriteria(BaseModel):
    diagnosis_code: str = "44054006"
    medication: str = "metformin"
    minimum_age: int = 18
    observation_code: str = "4548-4"
    threshold: float = 5.7
    comparison_operator: Literal[">"] = ">"
    date_rule: Literal["strictly_later_calendar_date"] = "strictly_later_calendar_date"
    counting_method: Literal["distinct_patient"] = "distinct_patient"


class ClinicalQueryRequest(BaseModel):
    criteria: ClinicalCriteria | None = None
    source: str = "manual"


class ClinicalResultOut(ORMModel):
    id: str
    run_id: str
    cohort_count: int
    total_patients_evaluated: int
    funnel: list[dict[str, Any]] | None = None
    exclusions: list[dict[str, Any]] | None = None
    warnings: list[dict[str, Any]] | None = None
    dataset_fingerprints: dict[str, Any] | None = None
    execution_duration_ms: int | None = None
    is_demo_data: bool = False
    result_payload: dict[str, Any] | None = None
    created_at: datetime


class ClinicalQueryResponse(BaseModel):
    query_id: str
    result: ClinicalResultOut
    query_version: str
    approved: bool = True
    message: str | None = None
