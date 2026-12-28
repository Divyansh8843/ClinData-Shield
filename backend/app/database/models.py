"""PostgreSQL/SQLite metadata models for ClinData Shield."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


def _uuid() -> str:
    return str(uuid.uuid4())


class Dataset(Base):
    __tablename__ = "datasets"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    filename: Mapped[str] = mapped_column(String(512), nullable=False)
    dataset_type: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="uploaded")
    record_count: Mapped[int] = mapped_column(Integer, default=0)
    file_size_bytes: Mapped[int] = mapped_column(Integer, default=0)
    fingerprint: Mapped[str | None] = mapped_column(String(64), nullable=True)
    raw_path: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    processed_path: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    schema_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    is_demo_data: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    quality_reports = relationship(
        "DataQualityReport",
        back_populates="dataset",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class ProcessingRun(Base):
    __tablename__ = "processing_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    status: Mapped[str] = mapped_column(String(32), default="pending")
    stage: Mapped[str] = mapped_column(String(64), default="queued")
    progress_pct: Mapped[int] = mapped_column(Integer, default=0)
    message: Mapped[str | None] = mapped_column(Text, nullable=True)
    dataset_ids: Mapped[list | None] = mapped_column(JSON, nullable=True)
    is_demo_data: Mapped[bool] = mapped_column(Boolean, default=False)
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class DataQualityReport(Base):
    __tablename__ = "data_quality_reports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    dataset_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False
    )
    processing_run_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    summary: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    missing_values: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    duplicates: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    invalid_dates: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    invalid_references: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    unit_issues: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    column_profile: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    dataset = relationship("Dataset", back_populates="quality_reports")


class ClinicalQuery(Base):
    __tablename__ = "clinical_queries"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    query_version: Mapped[str] = mapped_column(String(64), nullable=False)
    query_name: Mapped[str] = mapped_column(String(256), nullable=False)
    criteria: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    source: Mapped[str] = mapped_column(String(64), default="manual")  # manual | ai
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    results = relationship("QueryResult", back_populates="query")


class QueryResult(Base):
    __tablename__ = "query_results"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    query_id: Mapped[str] = mapped_column(String(36), ForeignKey("clinical_queries.id"))
    run_id: Mapped[str] = mapped_column(String(36), nullable=False)
    cohort_count: Mapped[int] = mapped_column(Integer, nullable=False)
    total_patients_evaluated: Mapped[int] = mapped_column(Integer, default=0)
    funnel: Mapped[list | None] = mapped_column(JSON, nullable=True)
    exclusions: Mapped[list | None] = mapped_column(JSON, nullable=True)
    warnings: Mapped[list | None] = mapped_column(JSON, nullable=True)
    dataset_fingerprints: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    execution_duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_demo_data: Mapped[bool] = mapped_column(Boolean, default=False)
    result_payload: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    query = relationship("ClinicalQuery", back_populates="results")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    actor: Mapped[str] = mapped_column(String(128), default="system")
    resource_type: Mapped[str | None] = mapped_column(String(64), nullable=True)
    resource_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    details: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class GeneratedReport(Base):
    __tablename__ = "generated_reports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    report_type: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(256), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="ready")
    query_result_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    file_path: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    csv_path: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    pdf_path: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    meta: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    is_demo_data: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
