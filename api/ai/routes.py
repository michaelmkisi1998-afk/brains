from fastapi import APIRouter

from ai import budget
from ai.budget import MyAi
from core.access import Database, SignedIn

router = APIRouter(prefix="/api/v1/me")


@router.get("/ai")
def mine(person: SignedIn, db: Database) -> MyAi:
    return budget.mine(db, person.user.id)
