"""What every request body shares."""

from pydantic import BaseModel, ConfigDict, field_validator


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid")

    @field_validator("*", mode="before")
    @classmethod
    def _can_be_saved(cls, value: object) -> object:
        if isinstance(value, str) and "\x00" in value:
            raise ValueError("Postgres cannot save this character")
        return value
