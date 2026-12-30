"""A short start for each kind of form. Only what every such form has, never research content."""

from typing import Any

from modules.instruments.definition import FormDefinition
from modules.instruments.schemas import FormKind

Json = dict[str, Any]


def _ask(key: str, type: str, label: str, hint: str = "", **more: Any) -> Json:
    out: Json = {"key": key, "type": type, "label": {"en": label}, **more}
    return out | ({"hint": {"en": hint}} if hint else {})


def _choices(*pairs: tuple[str, str]) -> list[Json]:
    return [{"value": value, "label": {"en": label}} for value, label in pairs]


def _section(title: str, *questions: Json) -> Json:
    return {"title": {"en": title}, "questions": list(questions)}


NOTES = "Write the main points. Leave out the names of people."
_OPEN = _ask("opening", "long_text", "Please tell me about your experience with this topic.", NOTES)
_CLOSE = _ask("closing", "long_text", "Is there anything else that you would like to add?", NOTES)
_WHEN: Json = {"constraints": {"not_future": True}, "required": True}

STARTERS: dict[FormKind, Json] = {
    "questionnaire": {
        "requires_consent": True,
        "sections": [
            _section(
                "About you",
                _ask(
                    "age",
                    "integer",
                    "How old are you, in years?",
                    constraints={"min": 0, "max": 120},
                ),
                _ask(
                    *("sex", "single_select", "What is your sex?"),
                    options=_choices(("female", "Female"), ("male", "Male")),
                ),
            )
        ],
    },
    "observation_checklist": {
        "sections": [
            _section(
                "The observation",
                _ask("observed_on", "date", "Date of the observation", **_WHEN),
                _ask("started_at", "time", "Time when it started"),
                _ask("remarks", "long_text", "Remarks", NOTES),
            )
        ],
    },
    "record_extraction": {
        "sections": [
            _section(
                "The record",
                _ask(
                    *("study_number", "short_text", "Study number of this record"),
                    "Give each record a new number. Do not use the number of the patient.",
                    required=True,
                ),
                _ask("record_date", "date", "Date on the record", **_WHEN),
                _ask("remarks", "long_text", "Remarks", NOTES),
            )
        ],
    },
    "interview_guide": {
        "requires_consent": True,
        "sections": [_section("The interview", _OPEN, _CLOSE)],
    },
    "focus_group_guide": {
        "requires_consent": True,
        "sections": [
            _section(
                "Who takes part",
                _ask(
                    *("participants", "repeat_group", "Everyone in the discussion"),
                    constraints={"min": 1},
                    questions=[
                        _ask(
                            *("participant", "short_text", "Number of this person, such as P1"),
                            "Use a number, so that nobody can be recognised.",
                            required=True,
                        ),
                        _ask(
                            *("role", "single_select", "Role in the discussion"),
                            required=True,
                            options=_choices(
                                ("participant", "Participant"),
                                ("moderator", "Moderator"),
                                ("note_taker", "Note taker"),
                            ),
                        ),
                    ],
                ),
            ),
            _section("The discussion", _OPEN, _CLOSE),
        ],
    },
}


def starter(kind: FormKind) -> FormDefinition:
    return FormDefinition.model_validate(STARTERS[kind])
