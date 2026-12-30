"""What every request body shares."""

import re
from typing import Annotated, Any

from fastapi import Header
from pydantic import BaseModel, ConfigDict, field_validator

Version = Annotated[int, Header(alias="If-Match")]
"""The version that the person was looking at. If there is a newer one, the answer is 412."""
Key = Annotated[str | None, Header(alias="Idempotency-Key")]
"""The same for a request that is sent again, so that nothing is made twice."""


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid")

    @field_validator("*", mode="before")
    @classmethod
    def _can_be_saved(cls, value: Any) -> Any:
        """At any depth. Postgres can keep neither of these."""
        waiting = [value]
        while waiting:
            one: Any = waiting.pop()
            if isinstance(one, dict):
                waiting += [*one.keys(), *one.values()]  # pyright: ignore[reportUnknownArgumentType, reportUnknownMemberType]
            elif isinstance(one, list):
                waiting += one  # pyright: ignore[reportUnknownArgumentType]
            elif isinstance(one, str) and re.search("[\x00\ud800-\udfff]", one):
                raise ValueError("This text has a character that cannot be saved")
        return value
