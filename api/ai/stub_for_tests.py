"""Stands in for Claude. Answers are given in advance, and every question is kept."""

from collections.abc import Callable
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

import pytest
from pydantic import BaseModel, SecretStr

from ai import budget, client
from ai.client import AiSettings, Reply, Used
from core.database import transaction

Answer = BaseModel | str | Exception | Callable[[dict[str, Any]], "BaseModel | str"]
"""A function gets the whole question, and can answer about the IDs in it."""


@dataclass
class Claude:
    answers: list[Answer] = field(default_factory=list[Answer])
    asked: list[dict[str, Any]] = field(default_factory=list[dict[str, Any]])
    stop: str = "end_turn"
    used: Used = field(default_factory=lambda: Used("claude-opus-5-6", 1000, 0, 0, 1000))

    def call(self, **question: Any) -> Reply:
        self.asked.append(question)
        assert self.answers, "Claude was asked once more than the test expects"
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        if callable(answer):
            answer = answer(question)
        text = answer if isinstance(answer, str) else answer.model_dump_json()
        return Reply(text, self.stop, [self.used])


def stand_in(monkeypatch: pytest.MonkeyPatch, *, app: int = 1000, account: int = 1000) -> Claude:
    made = Claude()
    monkeypatch.setattr(client, "call", made.call)
    monkeypatch.setattr(client, "settings", lambda: AiSettings(ai_key=SecretStr("a key for tests")))
    with transaction() as db:
        budget.set_limit(db, "app", None, Decimal(app))
        budget.set_limit(db, "account", None, Decimal(account))
    return made
