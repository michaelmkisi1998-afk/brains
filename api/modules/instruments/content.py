"""One version of a form, as rows and as the JSON that everything else reads."""

from collections.abc import Iterator, Sequence
from typing import Any
from uuid import UUID

from sqlalchemy import JSON, delete, insert, select
from sqlalchemy.orm import Session

from core.database import new_id
from modules.instruments.definition import FormDefinition, FormQuestionText
from modules.instruments.models import (
    ChoiceOption,
    FormQuestion,
    FormSection,
    FormVersion,
    QuestionComponent,
)
from modules.instruments.schemas import Serves

Json = dict[str, Any]


def _every(questions: Sequence[FormQuestionText]) -> Iterator[FormQuestionText]:
    for one in questions:
        yield one
        yield from _every(one.questions)


def keys(definition: FormDefinition) -> set[str]:
    return {q.key for s in definition.sections for q in _every(s.questions)}


# From rows


def _clean(**values: Any) -> Json:
    return {name: value for name, value in values.items() if value}


def read(db: Session, row: FormVersion) -> tuple[FormDefinition, Serves]:
    """`row` was read before its parts, so its row_version is never newer than they are."""
    options: dict[UUID, list[Json]] = {}
    for one in db.scalars(
        select(ChoiceOption)
        .where(ChoiceOption.project_id == row.project_id, ChoiceOption.version_id == row.id)
        .order_by(ChoiceOption.position)
    ):
        options.setdefault(one.question_id, []).append({"value": one.value, "label": one.label})
    questions = db.scalars(
        select(FormQuestion)
        .where(FormQuestion.project_id == row.project_id, FormQuestion.version_id == row.id)
        .order_by(FormQuestion.position)
    ).all()
    inside: dict[UUID, list[FormQuestion]] = {}  # By section, or by repeat group.
    for q in questions:
        inside.setdefault(q.repeat_group_id or q.section_id, []).append(q)

    def asked_in(place: UUID) -> list[Json]:
        return [
            {"key": q.question_key, "type": q.question_type, "label": q.label}
            | _clean(hint=q.hint, required=q.is_required, constraints=q.constraints)
            | _clean(relevance=q.relevance, calculation=q.calculation, identifier=q.is_identifier)
            | _clean(options=options.get(q.id), questions=asked_in(q.id))
            for q in inside.get(place, ())
        ]

    ids = {q.id: q.question_key for q in questions}
    found = served(db, row)
    sections = db.scalars(
        select(FormSection)
        .where(FormSection.project_id == row.project_id, FormSection.version_id == row.id)
        .order_by(FormSection.position)
    )
    definition = FormDefinition.model_validate(
        {
            "languages": row.languages,
            "requires_consent": row.requires_consent,
            "consent_text": row.consent_text,
            "gps_enabled": row.gps_enabled,
            "sections": [
                {"title": s.title, "relevance": s.relevance, "questions": asked_in(s.id)}
                for s in sections
            ],
        }
    )
    return definition, {ids[i]: parts for i, parts in found.items() if i in ids}


def served(db: Session, row: FormVersion) -> dict[UUID, list[UUID]]:
    out: dict[UUID, list[UUID]] = {}
    query = select(QuestionComponent).where(QuestionComponent.project_id == row.project_id)
    query = query.where(QuestionComponent.version_id == row.id).order_by(QuestionComponent.id)
    for one in db.scalars(query):
        out.setdefault(one.question_id, []).append(one.component_id)
    return out


# To rows


def set_head(row: FormVersion, definition: FormDefinition) -> None:
    row.languages = list(definition.languages)
    row.requires_consent = definition.requires_consent
    row.consent_text = definition.consent_text or None
    row.gps_enabled = definition.gps_enabled


def write(
    db: Session, row: FormVersion, user: UUID, definition: FormDefinition, serves: Serves
) -> None:
    """Puts this in the place of everything that the draft had."""
    db.execute(delete(FormSection).where(FormSection.version_id == row.id))
    same = {"project_id": row.project_id, "version_id": row.id, "created_by": user}
    sections: list[Json] = []
    questions: list[Json] = []
    options: list[Json] = []
    parts: list[Json] = []

    def add(one: Json, section: UUID, group: UUID | None, position: int) -> None:
        id = new_id()
        kind = one["type"]
        questions.append(
            same
            | {"id": id, "section_id": section, "repeat_group_id": group, "position": position}
            | {"question_key": one["key"], "question_type": kind, "label": one["label"]}
            | {"hint": one.get("hint"), "is_required": one.get("required", False)}
            | {"constraints": one.get("constraints", {}), "relevance": one.get("relevance")}
            | {"is_identifier": one.get("identifier", False)}
            | {
                "calculation": one.get("calculation")
                or (JSON.NULL if kind == "calculated" else None)
            }
        )
        for n, option in enumerate(one.get("options", ()), 1):
            options.append(same | {"id": new_id(), "question_id": id, "position": n} | option)
        for part in serves.get(one["key"], ()):
            parts.append(same | {"id": new_id(), "question_id": id, "component_id": part})
        for n, child in enumerate(one.get("questions", ()), 1):
            add(child, section, id, n)

    for n, section in enumerate(definition.as_json()["sections"], 1):
        id = new_id()
        words = {"title": section["title"], "relevance": section.get("relevance")}
        sections.append(same | {"id": id, "position": n} | words)
        for m, question in enumerate(section["questions"], 1):
            add(question, id, None, m)
    # In this order, because each row points at one before it.
    for table, rows in (
        (FormSection, sections),
        (FormQuestion, questions),
        (ChoiceOption, options),
        (QuestionComponent, parts),
    ):
        if rows:
            db.execute(insert(table), rows)
