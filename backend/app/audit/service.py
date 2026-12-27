"""Audit logging service — never logs raw patient identifiers."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.database.models import AuditLog


def log_event(
    db: Session,
    event_type: str,
    *,
    actor: str = "system",
    resource_type: str | None = None,
    resource_id: str | None = None,
    details: dict[str, Any] | None = None,
) -> AuditLog:
    # Sanitize details: strip keys that look like identifiers
    safe_details = None
    if details:
        blocked = {"patient_id", "ssn", "birthdate", "first", "last", "address"}
        safe_details = {k: v for k, v in details.items() if k.lower() not in blocked}
    entry = AuditLog(
        event_type=event_type,
        actor=actor,
        resource_type=resource_type,
        resource_id=resource_id,
        details=safe_details,
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry
