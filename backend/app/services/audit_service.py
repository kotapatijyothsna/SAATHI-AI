"""AuditLogService: immutable-style accountability log for requests, approvals, changes, and completions."""

from __future__ import annotations

import json
from typing import Any, Optional

from sqlalchemy.orm import Session

from backend.app.models.care_circle import AuditLog


def record_audit(
    db: Session,
    owner_user_id: int,
    actor_user_id: Optional[int],
    actor_name: str,
    actor_role: str,
    action: str,
    object_type: str,
    object_id: Optional[int] = None,
    reason: Optional[str] = None,
    details: Optional[dict[str, Any]] = None,
) -> AuditLog:
    entry = AuditLog(
        owner_user_id=owner_user_id,
        actor_user_id=actor_user_id,
        actor_name=(actor_name or "System")[:150],
        actor_role=(actor_role or "user")[:40],
        action=action[:80],
        object_type=object_type[:60],
        object_id=object_id,
        reason=reason,
        details_json=json.dumps(details, default=str) if details else None,
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry


def list_audit_logs(
    db: Session,
    owner_user_id: int,
    object_type: Optional[str] = None,
    limit: int = 100,
) -> list[dict[str, Any]]:
    query = db.query(AuditLog).filter(AuditLog.owner_user_id == owner_user_id)
    if object_type:
        query = query.filter(AuditLog.object_type == object_type)
    rows = query.order_by(AuditLog.created_at.desc(), AuditLog.id.desc()).limit(max(1, min(limit, 300))).all()

    out: list[dict[str, Any]] = []
    for row in rows:
        parsed_details = None
        if row.details_json:
            try:
                parsed_details = json.loads(row.details_json)
            except Exception:
                parsed_details = {"raw": row.details_json}
        out.append(
            {
                "id": row.id,
                "owner_user_id": row.owner_user_id,
                "actor_user_id": row.actor_user_id,
                "actor_name": row.actor_name,
                "actor_role": row.actor_role,
                "action": row.action,
                "object_type": row.object_type,
                "object_id": row.object_id,
                "reason": row.reason,
                "details": parsed_details,
                "created_at": row.created_at,
            }
        )
    return out
