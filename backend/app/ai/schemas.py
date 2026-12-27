"""Structured AI output schemas."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class ExtractedCriteria(BaseModel):
    diagnosis_code: str = "44054006"
    medication: str = "metformin"
    minimum_age: int = 18
    observation_code: str = "4548-4"
    threshold: float = 5.7
    comparison_operator: Literal[">"] = ">"
    date_rule: Literal["strictly_later_calendar_date"] = "strictly_later_calendar_date"
    counting_method: Literal["distinct_patient"] = "distinct_patient"
    supported: bool = True
    unsupported_reason: str | None = None


class AIAskRequest(BaseModel):
    question: str = Field(min_length=3)
    mode: Literal["research", "quality", "dictionary", "explain"] = "research"
    quality_report_id: str | None = None
    result_id: str | None = None


class AIAskResponse(BaseModel):
    answer: str
    criteria: ExtractedCriteria | None = None
    approved: bool = False
    executed: bool = False
    result: dict | None = None
    llm_available: bool = False
    used_fallback: bool = False
    is_demo_data: bool = False
