"""Marks the owner of BRAINS, once: python -m core.owner

Reads the owner's email from the private setting BRAINS_OWNER_EMAIL. It uses the database
owner's connection, because the running app is not able to make anyone an owner or admin.
"""

import sys

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from core.activity import write_down
from core.models import User
from core.settings import OwnerSettings


def mark_owner(migration_url: str, email: str) -> str:
    engine = create_engine(migration_url)
    try:
        with Session(engine) as db, db.begin():
            user = db.scalar(select(User).where(User.email == email.strip().lower()))
            owner = db.scalar(select(User).where(User.is_owner))
            if not email.strip():
                raise SystemExit("Set BRAINS_OWNER_EMAIL first.")
            if owner:
                if user and owner.id == user.id:
                    return "This account is already the owner."
                raise SystemExit("BRAINS already has an owner. Nothing was changed.")
            if not user or user.status != "active" or not user.email_verified_at:
                raise SystemExit("Sign up with that email and confirm it first.")
            if not user.totp_on_at:
                # Otherwise someone who knows the password could add their own phone first.
                raise SystemExit("Turn on two-step sign-in for that account first.")
            user.is_admin = user.is_owner = True
            write_down(
                db, "account.made_owner", actor=None, kind="system", target=("user", user.id)
            )
            return "Done. HQ is now in the menu."
    finally:
        engine.dispose()


if __name__ == "__main__":
    private = OwnerSettings()  # pyright: ignore[reportCallIssue]
    sys.stdout.write(
        mark_owner(private.migration_url.get_secret_value(), private.owner_email.get_secret_value())
        + "\n"
    )
