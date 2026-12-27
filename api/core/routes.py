"""Accounts, sign-in, HQ login records, scheduled work and health."""

from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import select, text, tuple_

from core import accounts, jobs, two_step
from core.access import (
    Database,
    FromVisitor,
    InHq,
    Person,
    RightPassword,
    SignedIn,
    from_schedule,
    give_cookie,
    take_cookie,
)
from core.account_schemas import (
    Code,
    EmailOnly,
    LoginRecord,
    LoginRecords,
    Me,
    Message,
    PasswordOnly,
    RecoveryCodes,
    SignInBody,
    SignInResult,
    SignUp,
    TokenAndPassword,
    TwoStepStart,
)
from core.models import LoginEvent, User
from core.problems import Problem
from core.queue import count

router = APIRouter(prefix="/api")
DAYS = accounts.SESSION.days
CHECK_EMAIL = "Check your email. If the address can be used, a link is on its way."


def _limit(request: Request, visitor: FromVisitor) -> None:
    """Stops one address from sending floods of email. High enough for a computer lab."""
    if count(f"email:{visitor.address}", 3600) > 60:
        raise Problem(429, "too_many_tries", "Too many tries", "Wait an hour.", wait=3600)


def _me(user: User, person: Person | None = None) -> Me:
    return Me(
        id=user.id,
        full_name=user.full_name or "",
        email=user.email or "",
        locale=user.locale,
        is_admin=user.is_admin,
        is_owner=user.is_owner,
        two_step_on=user.totp_on_at is not None,
        hq_open=bool(person and user.is_admin and two_step.is_fresh(person.session)),
    )


@router.post("/v1/auth/sign-up", status_code=202, dependencies=[Depends(_limit)])
def sign_up(body: SignUp, db: Database) -> Message:
    accounts.sign_up(db, body)
    return Message(message=CHECK_EMAIL)


@router.post("/v1/auth/confirm-email/resend", status_code=202, dependencies=[Depends(_limit)])
def send_again(body: EmailOnly, db: Database) -> Message:
    accounts.ask_for_confirmation(db, body.email)
    return Message(message=CHECK_EMAIL)


def _welcome(user: User) -> SignInResult:
    return SignInResult(me=None if user.totp_on_at else _me(user))


@router.post("/v1/auth/confirm-email")
def confirm_email(
    body: TokenAndPassword, db: Database, visitor: FromVisitor, response: Response
) -> SignInResult:
    token, user = accounts.confirm_email(db, body.token, body.password, visitor)
    give_cookie(response, token, DAYS)
    return _welcome(user)


@router.post("/v1/auth/sign-in")
def sign_in(
    body: SignInBody, db: Database, visitor: FromVisitor, response: Response
) -> SignInResult:
    token, user = accounts.sign_in(db, body.email, body.password, visitor)
    give_cookie(response, token, DAYS)
    return _welcome(user)


@router.post("/v1/auth/password-reset", status_code=202, dependencies=[Depends(_limit)])
def ask_for_reset(body: EmailOnly, db: Database) -> Message:
    accounts.ask_for_reset(db, body.email)
    return Message(message=CHECK_EMAIL)


@router.post("/v1/auth/password-reset/finish")
def finish_reset(body: TokenAndPassword, db: Database, visitor: FromVisitor) -> Message:
    accounts.reset_password(db, body.token, body.password, visitor)
    return Message(message="Your new password is saved. Sign in with it.")


@router.post("/v1/auth/refresh", status_code=204)
def refresh(person: SignedIn, db: Database, response: Response) -> None:
    give_cookie(response, accounts.renew(db, person.session), DAYS)


@router.post("/v1/auth/sign-out", status_code=204)
def sign_out(person: RightPassword, db: Database, response: Response) -> None:
    accounts.sign_out(db, person.session)
    take_cookie(response)


@router.post("/v1/auth/sign-out-everywhere", status_code=204)
def sign_out_everywhere(person: SignedIn, db: Database, response: Response) -> None:
    accounts.sign_out_everywhere(db, person.user.id)
    take_cookie(response)


@router.get("/v1/me")
def me(person: SignedIn) -> Me:
    return _me(person.user, person)


@router.post("/v1/auth/two-step/start")
def start_two_step(
    body: PasswordOnly, person: SignedIn, db: Database, visitor: FromVisitor
) -> TwoStepStart:
    return two_step.begin(db, person.user, body.password, visitor)


@router.post("/v1/auth/two-step/turn-on")
def turn_on_two_step(
    body: Code, person: SignedIn, db: Database, visitor: FromVisitor
) -> RecoveryCodes:
    return RecoveryCodes(
        codes=two_step.turn_on(db, person.user, person.session, body.code, visitor)
    )


@router.post("/v1/auth/two-step/enter")
def enter_code(
    body: Code, person: RightPassword, db: Database, visitor: FromVisitor, response: Response
) -> Me:
    """Finishes signing in, or opens HQ again for an admin."""
    halfway = person.session.two_step_at is None
    two_step.enter(db, person.user, person.session, body.code, visitor)
    if halfway:
        give_cookie(
            response, accounts.finish_sign_in(db, person.user, person.session, visitor), DAYS
        )
    return _me(person.user, person)


@router.get("/v1/hq/logins")
def logins(_: InHq, db: Database, cursor: UUID | None = None, limit: int = 50) -> LoginRecords:
    limit = min(max(limit, 1), 100)
    query = select(LoginEvent).order_by(LoginEvent.created_at.desc(), LoginEvent.id.desc())
    if cursor and (last := db.get(LoginEvent, cursor)):
        place = tuple_(LoginEvent.created_at, LoginEvent.id)
        query = query.where(place < (last.created_at, last.id))
    rows = db.scalars(query.limit(limit + 1)).all()
    items = [LoginRecord.model_validate(row) for row in rows[:limit]]
    return LoginRecords(items=items, next=items[-1].id if len(rows) > limit else None)


@router.post("/internal/sweep-jobs", dependencies=[Depends(from_schedule)])
def sweep_jobs() -> Message:
    return Message(message=f"{jobs.sweep()} jobs sent again")


@router.get("/live")
def live() -> Message:
    return Message(message="BRAINS is running")


@router.get("/health")
def health(db: Database) -> Message:
    db.execute(text("SELECT 1"))
    return Message(message="BRAINS and its database are working")
