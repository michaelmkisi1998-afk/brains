"""A creating request that is sent twice, such as after a lost connection, is done once."""

from datetime import UTC, datetime, timedelta
from hashlib import sha256
from uuid import UUID

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from core.database import new_id
from core.models import RememberedRequest
from core.problems import Problem

KEEP = timedelta(hours=24)


def once(
    db: Session, user: UUID, route: str, key: str | None, body: BaseModel, id: UUID
) -> UUID | None:
    """The ID made by the first request, or None if this one is the first."""
    if not key:
        return None
    digest = sha256(body.model_dump_json().encode()).digest()
    row = {"id": new_id(), "user_id": user, "route": route, "key": key[:100], "made_id": id}
    row |= {"request_sha256": digest, "expires_at": datetime.now(UTC) + KEEP}
    # A second request sent at the same moment waits here until the first has finished.
    added = insert(RememberedRequest).values(row).on_conflict_do_nothing()
    if db.scalar(added.returning(RememberedRequest.id)):
        return None
    first = db.scalars(
        select(RememberedRequest).where(
            RememberedRequest.user_id == user,
            RememberedRequest.route == route,
            RememberedRequest.key == key[:100],
        )
    ).one()
    if first.request_sha256 != digest:
        raise Problem(409, "key_used", "This key was used for a different request")
    return first.made_id
