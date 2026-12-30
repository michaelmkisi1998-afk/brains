"""What is really sent to Claude, to Anthropic itself or by OpenRouter. The network is made up."""

import json
from collections.abc import Callable
from typing import Any

import anthropic
import httpx2 as httpx
import pytest
from pydantic import BaseModel, SecretStr

from ai import client
from ai.client import AiSettings, Reply, Unreachable, Used
from ai.gateway import PRICES


class Colour(BaseModel):
    colour: str


Answer = tuple[str, str] | int | bytes
"""The text and why it stopped, the status of a fault, or exactly what comes back."""
Net = Callable[..., list[httpx.Request]]


def events(model: str, text: str, stop: str) -> bytes:
    usage = {"input_tokens": 100, "output_tokens": 0}
    start: dict[str, Any] = {
        "id": "m",
        "type": "message",
        "role": "assistant",
        "model": model,
        "content": [],
    }
    start |= {"stop_reason": None, "stop_sequence": None, "usage": usage}
    block = {"type": "text", "text": ""}
    parts: list[dict[str, Any]] = [
        {"type": "message_start", "message": start},
        {"type": "content_block_start", "index": 0, "content_block": block},
        {"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": text}},
        {"type": "content_block_stop", "index": 0},
        {"type": "message_delta", "delta": {"stop_reason": stop}, "usage": {"output_tokens": 7}},
        {"type": "message_stop"},
    ]
    return "".join(f"event: {p['type']}\ndata: {json.dumps(p)}\n\n" for p in parts).encode()


@pytest.fixture
def net(monkeypatch: pytest.MonkeyPatch) -> Net:
    def set_up(key: str, *answers: Answer) -> list[httpx.Request]:
        seen: list[httpx.Request] = []
        left = list(answers)

        def answer(request: httpx.Request) -> httpx.Response:
            seen.append(request)
            now = left.pop(0)
            if isinstance(now, int):
                return httpx.Response(now, json={"error": {"message": "no"}})
            model = json.loads(request.content)["model"]
            kind = {"content-type": "text/event-stream"}
            body = now if isinstance(now, bytes) else events(model, *now)
            return httpx.Response(200, headers=kind, content=body)

        real = anthropic.Anthropic

        def made(**given: Any) -> anthropic.Anthropic:
            line = httpx.Client(transport=httpx.MockTransport(answer))
            return real(**given, http_client=line)

        monkeypatch.setattr(anthropic, "Anthropic", made)
        monkeypatch.setattr(client, "settings", lambda: AiSettings(ai_key=SecretStr(key)))
        monkeypatch.setattr(client, "_claude", client._claude.__wrapped__)  # pyright: ignore[reportPrivateUsage]
        monkeypatch.setenv("ANTHROPIC_API_KEY", "a stray key on this PC")
        monkeypatch.delenv("ANTHROPIC_BASE_URL", raising=False)
        return seen

    return set_up


def ask(may_go_on: Callable[[], bool] = lambda: True) -> Reply:
    return client.call(
        model="claude-opus-5-6",
        system="Be exact.",
        shared="The sky is blue.",
        question="Which colour?",
        schema=Colour,
        most_tokens=100,
        effort="low",
        may_go_on=may_go_on,
    )


BLUE = '{"colour": "blue"}'


def test_openrouter_is_asked_for_claude_and_nobody_else(net: Net) -> None:
    seen = net("sk-or-v1-for-tests", (BLUE, "end_turn"))
    assert ask() == Reply(BLUE, "end_turn", [Used("claude-opus-5-6", 100, 0, 0, 7)])
    [request] = seen
    assert str(request.url).split("?")[0] == "https://openrouter.ai/api/v1/messages"
    assert request.headers["authorization"] == "Bearer sk-or-v1-for-tests"
    assert "stray" not in str(request.headers.raw)
    sent = json.loads(request.content)
    assert sent["model"] == "anthropic/claude-opus-5.6"
    assert sent["provider"] == {"only": ["anthropic"], "data_collection": "deny"}
    assert "fallbacks" not in sent


def test_a_second_model_answers_what_the_first_refused(net: Net) -> None:
    seen = net("sk-or-v1-for-tests", ("", "refusal"), (BLUE, "end_turn"))
    got = ask()
    assert (got.text, got.stop) == (BLUE, "end_turn")
    assert [u.model for u in got.used] == ["claude-opus-5-6", "claude-opus-4-8"]
    assert {u.model for u in got.used} <= set(PRICES), "Both are paid for at their own price"
    assert json.loads(seen[1].content)["model"] == "anthropic/claude-opus-4.8"


def test_two_refusals_are_a_refusal(net: Net) -> None:
    net("sk-or-v1-for-tests", ("", "refusal"), ("", "refusal"))
    assert ask().stop == "refusal"


def test_a_fault_after_a_refusal_may_have_cost_something(net: Net) -> None:
    net("sk-or-v1-for-tests", ("", "refusal"), 502)
    with pytest.raises(Unreachable) as said:
        ask()
    assert (said.value.spent, said.value.again) == (True, True)


def test_nothing_more_is_sent_once_it_was_stopped(net: Net) -> None:
    seen = net("sk-or-v1-for-tests", ("", "refusal"), (BLUE, "end_turn"))
    with pytest.raises(client.Stopped):
        ask(lambda: False)
    assert len(seen) == 1


FAULT = b'event: error\ndata: {"type": "error", "error": {"type": "overloaded_error"}}\n\n'
WHOLE = events("anthropic/claude-opus-5.6", BLUE, "end_turn")
BEGUN = WHOLE[: WHOLE.index(b"event: message_delta")]


@pytest.mark.parametrize("body", [FAULT, BEGUN + FAULT, BEGUN])
def test_an_answer_that_breaks_off_is_tried_again_and_not_called_free(
    net: Net, body: bytes
) -> None:
    net("sk-or-v1-for-tests", body)
    with pytest.raises(Unreachable) as said:
        ask()
    assert (said.value.spent, said.value.again) == (True, True)


def test_a_key_of_anthropic_goes_to_anthropic(net: Net) -> None:
    seen = net("sk-ant-for-tests", (BLUE, "end_turn"))
    assert ask().used == [Used("claude-opus-5-6", 100, 0, 0, 7)]
    [request] = seen
    assert request.url.host == "api.anthropic.com"
    assert request.headers["authorization"] == "Bearer sk-ant-for-tests"
    sent = json.loads(request.content)
    assert (sent["model"], sent["fallbacks"]) == ("claude-opus-5-6", "default")
    assert "provider" not in sent
