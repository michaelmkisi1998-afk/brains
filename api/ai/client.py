"""The one place that talks to Claude. Only `gateway` may use it.

The key says who is asked: Anthropic itself, or OpenRouter, which passes the question on to
Anthropic and to nobody else.

Refusals: Claude's safety checks sometimes stop harmless health research. Another Claude model then
answers the same request: Anthropic does that by itself, and for OpenRouter we ask once more.
"""

import re
import time
from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache
from typing import TYPE_CHECKING, Any, Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from core.settings import ENV_FILE

if TYPE_CHECKING:
    from anthropic import Anthropic

OPENROUTER = "https://openrouter.ai/api"
ONLY_CLAUDE = {"provider": {"only": ["anthropic"], "data_collection": "deny"}}
SECOND = "claude-opus-4-8"
"""Answers what the first model refused."""
LOOK_EVERY = 3
"""Seconds between checks that nobody has stopped all AI."""


class AiSettings(BaseSettings):
    """For the worker only. The web-facing API must not even have this key."""

    model_config = SettingsConfigDict(env_prefix="BRAINS_", env_file=ENV_FILE, extra="ignore")

    ai_key: SecretStr = SecretStr("")
    """Empty until Mike adds it. Then every AI feature says that it is not set up."""
    ai_model: str = "claude-opus-5-6"


@lru_cache
def settings() -> AiSettings:
    return AiSettings()


@dataclass(frozen=True)
class Used:
    model: str
    fresh: int
    stored: int
    """Written to Claude's short memory, so that the next question on the same text is cheaper."""
    remembered: int
    out: int


@dataclass(frozen=True)
class Reply:
    text: str
    stop: str
    used: list[Used]


class Unreachable(Exception):
    """`spent` says whether Claude may have started, and so may have charged for it."""

    def __init__(self, reason: str, *, spent: bool, again: bool) -> None:
        super().__init__(reason)
        self.spent, self.again = spent, again


class Stopped(Exception):
    """All AI was stopped in HQ while this ran."""


@lru_cache
def _claude() -> "Anthropic":
    import anthropic

    # No tries of its own: they would cost money that is not written down, and go on after a stop.
    key = settings().ai_key.get_secret_value()
    there = OPENROUTER if _by_openrouter() else None
    return anthropic.Anthropic(api_key=key, base_url=there, timeout=300, max_retries=0)


def _by_openrouter() -> bool:
    return settings().ai_key.get_secret_value().startswith("sk-or-")


def _theirs(model: str) -> str:
    """OpenRouter's name: claude-opus-5-6 is anthropic/claude-opus-5.6 there."""
    return "anthropic/" + re.sub(r"-(\d+)-(\d+)$", r"-\1.\2", model)


def _ours(model: str) -> str:
    return model.removeprefix("anthropic/").replace(".", "-")


def call(
    *,
    model: str,
    system: str,
    shared: str,
    question: str,
    schema: type[Any],
    most_tokens: int,
    effort: Literal["low", "medium", "high"],
    may_go_on: Callable[[], bool],
) -> Reply:
    """`shared` comes first and is remembered for a few minutes, as several questions use it."""
    import anthropic

    extra: dict[str, Any] = {
        "fallbacks": "default",
        "betas": ["server-side-fallback-2026-07-01"],
    }
    if _by_openrouter():
        extra = {"extra_body": ONLY_CLAUDE}

    def ask(name: str) -> Any:
        return _ask(
            may_go_on,
            model=name,
            max_tokens=most_tokens,
            system=system,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": shared, "cache_control": {"type": "ephemeral"}},
                        {"type": "text", "text": question},
                    ],
                }
            ],
            output_config={
                "effort": effort,
                "format": {"type": "json_schema", "schema": anthropic.transform_schema(schema)},
            },
            **extra,
        )

    if not _by_openrouter():
        message = ask(model)
        return _reply(message, _used(message, model))
    message = ask(_theirs(model))
    used = _used(message, model)
    if message.stop_reason == "refusal":
        if not may_go_on():
            raise Stopped
        try:
            message = ask(_theirs(SECOND))
        except Unreachable as error:
            # The first one was answered, and perhaps charged for. So the highest cost stays.
            raise Unreachable(str(error), spent=True, again=error.again) from error
        used += _used(message, SECOND)
    return _reply(message, used)


def _reply(message: Any, used: list[Used]) -> Reply:
    texts = [block.text for block in message.content if block.type == "text"]
    return Reply(texts[-1] if texts else "", message.stop_reason or "", used)


def _ask(may_go_on: Callable[[], bool], **question: Any) -> Any:
    import anthropic

    started = False
    try:
        with _claude().beta.messages.stream(**question) as stream:
            looked = time.monotonic()
            for _ in stream:
                started = True
                if time.monotonic() - looked > LOOK_EVERY:
                    looked = time.monotonic()
                    if not may_go_on():
                        raise Stopped
            message = stream.get_final_message()
    except anthropic.APIStatusError as error:
        # A fault inside an answer that had begun still carries the 200 it began with.
        broken = error.status_code < 400
        again = broken or error.status_code in (408, 409, 429) or error.status_code >= 500
        spent = started or broken
        raise Unreachable(f"{error.status_code}", spent=spent, again=again) from error
    except anthropic.APIConnectionError as error:
        raise Unreachable("no connection", spent=True, again=True) from error
    if message.stop_reason is None:  # Its count of tokens is not complete either.
        raise Unreachable("cut short", spent=True, again=True)
    return message


def _used(message: Any, model: str) -> list[Used]:
    """One line for each model that worked on it, because their prices differ."""
    parts: list[Any] = list(message.usage.iterations or []) or [message.usage]
    return [
        Used(
            _ours(getattr(part, "model", None) or model),
            part.input_tokens,
            part.cache_creation_input_tokens or 0,
            part.cache_read_input_tokens or 0,
            part.output_tokens,
        )
        for part in parts
    ]
