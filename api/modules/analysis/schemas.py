from datetime import datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from core.bodies import Body
from modules.analysis.methods import Role
from modules.analysis.sample_size import Saturation
from modules.analysis.working import Calculation

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=5_000)]
Line = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=10, max_length=5_000)]


class StepVariableIn(Body):
    variable_id: UUID
    role: Role


class StepText(Body):
    objective_id: UUID
    question_id: UUID | None = None
    hypothesis_id: UUID | None = None
    method: str
    backup_method: str | None = None
    groups: int | None = Field(default=None, ge=2, le=50)
    """How many groups are compared, if any are."""
    rationale: Text
    """Why this method answers the objective."""
    variables: list[StepVariableIn] = Field(default=[], max_length=60)


class PlanText(Body):
    significance_level: float = Field(default=0.05, ge=0.001, le=0.2)
    primary_outcome_id: UUID | None = None
    subgroups: list[Line] = Field(default=[], max_length=20)
    missing_data_approach: Text | None = None


class Lock(Body):
    reason: Reason | None = None
    """Needed when this plan replaces a locked one."""
    data_already_seen: bool
    """The researcher says it. Once it was true, it stays true."""


class StepVariableShown(BaseModel):
    variable_id: UUID
    name: str
    role: Role


class StepShown(BaseModel):
    id: UUID
    row_version: int
    position: int
    objective_id: UUID
    question_id: UUID | None
    hypothesis_id: UUID | None
    method: str
    method_name: str
    backup_method: str | None
    backup_name: str | None
    groups: int | None
    assumptions: list[str]
    rationale: str
    is_exploratory: bool
    variables: list[StepVariableShown]
    problems: list[str] = []
    """What has to be put right before the plan can be locked."""


class PlanLine(BaseModel):
    id: UUID
    number: int
    status: Literal["draft", "locked"]
    locked_at: datetime | None
    replaced: bool
    made_after_data: bool


class PlanShown(PlanLine):
    row_version: int
    significance_level: float
    primary_outcome_id: UUID | None
    subgroups: list[str]
    missing_data_approach: str | None
    checksum: str | None
    steps: list[StepShown]
    problems: list[str] = []
    """What stops the lock and belongs to no single step."""
    out_of_date: list[UUID] = []
    """Objectives and variables of a locked plan that were changed or removed after the lock."""


class PlanChangeShown(BaseModel):
    from_number: int
    to_number: int
    reason: str
    data_already_seen: bool
    changes: list[str]
    made_at: datetime


class Plans(BaseModel):
    plans: list[PlanLine]
    changes: list[PlanChangeShown]
    data_seen: bool
    """Somebody has already said so, so it cannot be taken back."""


class MethodShown(BaseModel):
    key: str
    name: str
    does: str
    assumes: list[str]
    backup: str | None
    roles: list["RoleNeeded"]
    asks_groups: bool


class RoleNeeded(BaseModel):
    role: Role
    least: int
    most: int


class Question(Body):
    variables: list[StepVariableIn] = Field(max_length=60)
    groups: int | None = Field(default=None, ge=2, le=50)


class Suggested(BaseModel):
    """Nothing in `method` if the variables do not say enough yet."""

    method: str | None
    method_name: str | None
    why: str
    backup_method: str | None
    assumptions: list[str]


# Sample size


class Common(BaseModel):
    """Inside a body, which has already looked for characters that cannot be saved."""

    model_config = ConfigDict(extra="forbid")

    confidence: float = 0.95
    design_effect: float | None = None
    cluster_size: float | None = None
    cluster_likeness: float | None = None
    non_response: float = 0


class Powered(Common):
    power: float = 0.8
    ratio: float = 1


class OneProportion(Common):
    method: Literal["one_proportion"]
    expected: float
    margin: float
    population: int | None = None


class OneMean(Common):
    method: Literal["one_mean"]
    deviation: float
    margin: float
    population: int | None = None


class TwoProportions(Powered):
    method: Literal["two_proportions"]
    first: float
    second: float


class TwoMeans(Powered):
    method: Literal["two_means"]
    difference: float
    first_deviation: float
    second_deviation: float


class CaseControl(Powered):
    method: Literal["case_control"]
    exposed_controls: float
    odds_ratio: float


class Cohort(Powered):
    method: Literal["cohort"]
    risk_unexposed: float
    risk_ratio: float


class Survival(Powered):
    method: Literal["survival"]
    hazard_ratio: float
    event_part: float


Asked = Annotated[
    OneProportion | OneMean | TwoProportions | TwoMeans | CaseControl | Cohort | Survival,
    Field(discriminator="method"),
]


class SampleSizeAsked(Body):
    ask: Asked


class SampleSizeKept(Body):
    ask: Asked
    source: Text
    """Where the expected value comes from: an earlier study, a pilot, or 50% if there is none."""
    reference_id: UUID | None = None
    reasons: dict[str, Line] = Field(default={}, max_length=20)
    """Why each input was chosen, by its name."""


class SampleSizeShown(BaseModel):
    id: UUID
    made_at: datetime
    asked: dict[str, Any]
    calculation: Calculation
    source: str
    reference_id: UUID | None


class SampleSizes(BaseModel):
    items: list[SampleSizeShown]
    """The newest first."""
    saturation: list[Saturation]
