"""The controls of the whole app, what everyone may see of them, and requests for help."""

from typing import Literal
from uuid import UUID

from fastapi import APIRouter

from ai import budget
from ai.budget import AiUse
from core import switches
from core.access import AsOwner, Database, FromVisitor, InHq, SignedIn
from core.account_schemas import EmailOnly
from core.switches import Switches
from modules.hq import control, engine
from modules.hq.routes import confirm
from modules.hq.schemas import (
    AiLimit,
    AnnouncementList,
    AnnouncementShown,
    Answer,
    AskForHelp,
    Engine,
    Invited,
    InvitedList,
    NewAnnouncement,
    Notices,
    RequestList,
    SetSwitch,
    Summary,
    TipList,
    TipShown,
    TipText,
)

router = APIRouter(prefix="/api/v1")


@router.get("/notices")
def notices(db: Database) -> Notices:
    """Open to everyone, because the sign-in page needs it. Says nothing about any person."""
    now = switches.now(db)
    tips = [TipShown.model_validate(t) for t in control.tips(db, only_on=True)]
    return Notices(
        new_accounts=now.new_accounts, maintenance=now.maintenance, world=now.world, tips=tips
    )


@router.get("/announcements")
def announcements(_: SignedIn, db: Database) -> AnnouncementList:
    return _announced(db, only_now=True)


@router.get("/support")
def my_requests(me: SignedIn, db: Database) -> RequestList:
    return RequestList(items=control.requests(db, of=me.user.id))


@router.post("/support", status_code=201)
def ask_for_help(body: AskForHelp, me: SignedIn, db: Database) -> RequestList:
    control.ask_for_help(db, me.user, body.message)
    return RequestList(items=control.requests(db, of=me.user.id))


@router.get("/hq/summary")
def summary(_: InHq, db: Database) -> Summary:
    return engine.summary(db)


@router.get("/hq/switches")
def show_switches(_: InHq, db: Database) -> Switches:
    return switches.now(db)


@router.put("/hq/switches/{name}")
def turn(name: str, body: SetSwitch, me: AsOwner, db: Database, visitor: FromVisitor) -> Switches:
    confirm(db, me, body.code, visitor)
    return control.turn(db, me.user, name, body.value)


@router.get("/hq/ai")
def ai_use(_: InHq, db: Database) -> AiUse:
    return budget.use(db)


@router.put("/hq/ai/limit")
def limit_ai(body: AiLimit, me: AsOwner, db: Database, visitor: FromVisitor) -> AiUse:
    confirm(db, me, body.code, visitor)
    control.limit_ai(db, me.user, body)
    return budget.use(db)


@router.get("/hq/invitations")
def invited(_: InHq, db: Database) -> InvitedList:
    return InvitedList(items=[Invited.model_validate(i) for i in control.invited(db)])


@router.post("/hq/invitations", status_code=201)
def invite(body: EmailOnly, me: InHq, db: Database) -> InvitedList:
    control.invite(db, me.user, body.email)
    return invited(me, db)


@router.delete("/hq/invitations/{invitation_id}")
def take_back(invitation_id: UUID, me: InHq, db: Database) -> InvitedList:
    control.take_back(db, me.user, invitation_id)
    return invited(me, db)


@router.get("/hq/tips")
def every_tip(_: InHq, db: Database) -> TipList:
    return TipList(items=[TipShown.model_validate(t) for t in control.tips(db)])


@router.post("/hq/tips", status_code=201)
def add_tip(body: TipText, me: InHq, db: Database) -> TipList:
    control.add_tip(db, me.user, body)
    return every_tip(me, db)


@router.put("/hq/tips/{tip_id}")
def change_tip(tip_id: UUID, body: TipText, me: InHq, db: Database) -> TipList:
    control.change_tip(db, me.user, tip_id, body)
    return every_tip(me, db)


@router.delete("/hq/tips/{tip_id}")
def drop_tip(tip_id: UUID, me: InHq, db: Database) -> TipList:
    control.drop_tip(db, me.user, tip_id)
    return every_tip(me, db)


def _announced(db: Database, *, only_now: bool = False) -> AnnouncementList:
    rows = control.announcements(db, only_now=only_now)
    return AnnouncementList(items=[AnnouncementShown.model_validate(a) for a in rows])


@router.get("/hq/announcements")
def every_announcement(_: InHq, db: Database) -> AnnouncementList:
    return _announced(db)


@router.post("/hq/announcements", status_code=201)
def announce(
    body: NewAnnouncement, me: InHq, db: Database, visitor: FromVisitor
) -> AnnouncementList:
    confirm(db, me, body.code, visitor)
    control.announce(db, me.user, body.text)
    return _announced(db)


@router.post("/hq/announcements/{announcement_id}/end")
def end_announcement(announcement_id: UUID, me: InHq, db: Database) -> AnnouncementList:
    control.end_announcement(db, me.user, announcement_id)
    return _announced(db)


@router.get("/hq/support")
def every_request(
    _: InHq, db: Database, status: Literal["open", "closed"] | None = None
) -> RequestList:
    return RequestList(items=control.requests(db, status=status))


@router.post("/hq/support/{request_id}/answer")
def answer(request_id: UUID, body: Answer, me: InHq, db: Database) -> RequestList:
    control.answer(db, me.user, request_id, body.answer)
    return RequestList(items=control.requests(db))


@router.get("/hq/engine")
def look_at_engine(_: InHq, db: Database) -> Engine:
    return engine.look(db)


@router.post("/hq/jobs/{job_id}/again")
def try_again(job_id: UUID, me: InHq, db: Database) -> Engine:
    engine.try_again(db, me.user, job_id)
    return engine.look(db)


@router.post("/hq/jobs/{job_id}/cancel")
def cancel(job_id: UUID, me: InHq, db: Database) -> Engine:
    engine.cancel(db, me.user, job_id)
    return engine.look(db)
