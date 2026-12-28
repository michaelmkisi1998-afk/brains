"""What every request body shares."""

import re
from typing import Any

from pydantic import BaseModel, ConfigDict, field_validator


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
