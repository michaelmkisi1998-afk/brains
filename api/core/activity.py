from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from core.database import new_id
from core.models import AuditEvent
from core.requests import request_id


def write_down(
    db: Session,
    action: str,
    *,
    actor: UUID | None,
    kind: str = "user",
    project: UUID | None = None,
    target: tuple[str, UUID] | None = None,
    details: dict[str, Any] | None = None,
) -> UUID:
    """Proof of who did what, saved together with the change. IDs only, never content."""
    id = new_id()
    db.add(
        AuditEvent(
            id=id,
            project_id=project,
            actor_user_id=actor,
            actor_kind=kind,
            action=action,
            target_kind=target[0] if target else None,
            target_id=target[1] if target else None,
            details=details or {},
            request_id=request_id.get(),
        )
    )
    return id
