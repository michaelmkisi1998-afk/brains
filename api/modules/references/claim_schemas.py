from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

Verdict = Literal["supported", "partly_supported", "not_supported", "no_full_text"]


class SourceVerdict(BaseModel):
    """What the AI says about one claim."""

    claim_id: str
    verdict: Literal["supported", "partly_supported", "not_supported"]
    quote: str | None = Field(description="Word for word from the source, or null")
    explanation: str


class Verdicts(BaseModel):
    verdicts: list[SourceVerdict]


class SourceSays(BaseModel):
    reference_id: UUID
    title: str
    verdict: Verdict | None
    """Nothing if these words were never checked."""
    explanation: str | None
    passage: str | None
    """The exact words of the source."""
    page: str | None
    read_from: Literal["abstract", "full_text"] | None
    warning: str | None
    """Shown beside the claim until it is put right. Nothing if the source carries the claim."""


class ClaimShown(BaseModel):
    section_id: UUID
    section_name: str
    cite_id: str
    claim: str
    sources: list[SourceSays]


class Claims(BaseModel):
    claims: list[ClaimShown]
    checking: bool
    failed: str | None
