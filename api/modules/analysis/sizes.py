"""Sample size calculations that the researcher keeps, with the reason for every input."""

from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from core.activity import write_down
from core.database import new_id
from core.repeats import once
from modules.analysis import sample_size as formulas
from modules.analysis.models import SampleSize
from modules.analysis.schemas import Asked, SampleSizeKept, SampleSizes, SampleSizeShown
from modules.analysis.working import Adjust, Calculation
from modules.references import service as references

MOST_SHOWN = 50
ADJUST = ("population", "design_effect", "cluster_size", "cluster_likeness", "non_response")
RATIO = {"case_control": "controls_per_case", "cohort": "unexposed_per_exposed"}


def work_out(ask: Asked) -> Calculation:
    given: dict[str, Any] = ask.model_dump()
    method = str(given.pop("method"))
    adjust = Adjust(**{name: given.pop(name) for name in ADJUST if name in given})
    if method in RATIO:
        given[RATIO[method]] = given.pop("ratio")
    return getattr(formulas, method)(**given, adjust=adjust)


def keep(
    db: Session, project: UUID, user: UUID, body: SampleSizeKept, key: str | None = None
) -> SampleSizeShown:
    id = new_id()
    if first := once(db, user, f"size:{project}", key, body, id):
        return next(s for s in every(db, project).items if s.id == first)
    if body.reference_id:
        references.find(db, project, body.reference_id)
    made = work_out(body.ask)
    for one in made.inputs:
        one.reason = body.reasons.get(one.name, "")
        if one.expected:
            one.source = body.source
    asked = body.ask.model_dump()
    row = SampleSize(
        id=id,
        project_id=project,
        created_by=user,
        method=made.method,
        inputs={"asked": asked, "calculation": made.model_dump()},
        formula=made.formula,
        adjustments={k: asked[k] for k in ADJUST if asked.get(k)},
        expected_value_source=body.source,
        reference_id=body.reference_id,
        result_n=made.total,
    )
    db.add(row)
    db.flush()
    write_down(db, "sample_size.kept", actor=user, project=project, target=("sample_size", id))
    return _shown(row)


def _shown(row: SampleSize) -> SampleSizeShown:
    return SampleSizeShown(
        id=row.id,
        made_at=row.created_at,
        asked=row.inputs["asked"],
        calculation=Calculation.model_validate(row.inputs["calculation"]),
        source=row.expected_value_source,
        reference_id=row.reference_id,
    )


def every(db: Session, project: UUID) -> SampleSizes:
    query = select(SampleSize).where(SampleSize.project_id == project)
    rows = db.scalars(query.order_by(SampleSize.id.desc()).limit(MOST_SHOWN))
    return SampleSizes(items=[_shown(r) for r in rows], saturation=formulas.SATURATION)


def newest_size(db: Session, project: UUID) -> SampleSizeShown | None:
    query = select(SampleSize).where(SampleSize.project_id == project)
    row = db.scalar(query.order_by(SampleSize.id.desc()).limit(1))
    return _shown(row) if row else None
