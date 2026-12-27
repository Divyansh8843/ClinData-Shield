"""Dataset API schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import ConfigDict, Field

from app.schemas.common import ORMModel


class DatasetOut(ORMModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: str
    filename: str
    dataset_type: str
    status: str
    record_count: int
    file_size_bytes: int
    fingerprint: str | None = None
    schema_info: dict[str, Any] | None = Field(default=None, validation_alias="schema_json")
    is_demo_data: bool = False
    created_at: datetime
    updated_at: datetime


class DatasetProfileOut(ORMModel):
    dataset_id: str
    profile: dict[str, Any]
    is_demo_data: bool = False
