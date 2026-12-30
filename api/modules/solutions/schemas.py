from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from core.bodies import Body

Kind = Literal["text_fix", "structure_change", "objective_rewrite", "draft", "feedback_reply"]
TargetKind = Literal["section", "component", "feedback_item"]
Status = Literal["preparing", "ready", "applied", "rejected", "failed", "out_of_date"]


class NewChange(BaseModel):
    """One change, before the researcher has seen it."""

    target_kind: TargetKind
    target_id: UUID
    operation: Literal["replace"] = "replace"
    before: dict[str, Any]
    """What it was made from, read before the AI was asked. If the researcher has written
    something else since, the solution is out of date."""
    after: dict[str, Any]


class Prepared(BaseModel):
    solution: str
    rationale: str
    remaining_weakness: str | None = None
    alternatives: list[str] = []
    """Other methods that were considered. Shown only when asked for."""
    changes: list[NewChange]


class ChangeShown(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    target_kind: TargetKind
    target_id: UUID
    name: str
    """Such as the heading of the section."""
    before: dict[str, Any] | None
    after: dict[str, Any]
    edited_after: dict[str, Any] | None


class ProposalLine(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    kind: str
    origin: Literal["ai", "rule", "researcher"]
    status: Status
    issue_id: UUID | None
    feedback_item_id: UUID | None
    undoes_proposal_id: UUID | None
    problem: str
    solution: str | None
    decided_at: datetime | None
    created_at: datetime
    can_undo: bool = False


class ProposalShown(ProposalLine):
    rationale: str | None
    remaining_weakness: str | None
    alternatives: list[str]
    reject_reason: str | None
    error: str | None = None
    """Why it could not be prepared."""
    document_id: UUID | None = None
    """The document that it is about, for the way back and for preparing it again."""
    changes: list[ChangeShown]


class ProposalList(BaseModel):
    items: list[ProposalLine]


class Edited(Body):
    after: dict[str, Any]


class Rejected(Body):
    reason: str = ""


class Undo(Body):
    anyway: bool = False
    """Also when the text was changed again since. The newer text stays in the saved versions."""
