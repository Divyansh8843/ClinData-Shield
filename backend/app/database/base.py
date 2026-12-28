"""SQLAlchemy engine and session factory."""

from __future__ import annotations

from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings


class Base(DeclarativeBase):
    pass


def _make_engine():
    settings = get_settings()
    url = settings.database_url
    connect_args: dict = {}
    if url.startswith("sqlite"):
        connect_args = {"check_same_thread": False}
    # Neon and managed Postgres: keep connections healthy across idle periods
    return create_engine(
        url,
        future=True,
        connect_args=connect_args,
        pool_pre_ping=True,
        pool_recycle=300,
    )


engine = _make_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Create all metadata tables if missing (Neon/Postgres + SQLite)."""
    from app.database import models  # noqa: F401

    Base.metadata.create_all(bind=engine)
    # Verify critical tables exist (helps diagnose partial Neon schemas)
    from sqlalchemy import inspect

    inspector = inspect(engine)
    required = {
        "datasets",
        "processing_runs",
        "data_quality_reports",
        "clinical_queries",
        "query_results",
        "audit_logs",
        "generated_reports",
    }
    existing = set(inspector.get_table_names())
    missing = required - existing
    if missing:
        # Retry once — some managed DBs need a second pass after first create
        Base.metadata.create_all(bind=engine)
        existing = set(inspect(engine).get_table_names())
        missing = required - existing
        if missing:
            raise RuntimeError(f"Database tables still missing after create_all: {sorted(missing)}")
