"""Puts the university rules in the database: python -m modules.rule_pack.loader

Safe to repeat. It uses the database owner's connection, because the running app can only read
them. Changed rules need a new version, so that older projects keep the ones they started with.
A new version from here replaces what was published from HQ, so copy those changes into the file.
"""

import json
import sys
from datetime import date
from pathlib import Path
from typing import Any

from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import Session

from core.settings import OwnerSettings
from modules.rule_pack.models import Rule, RulePack, School
from modules.rule_pack.rules import CATEGORY, check_value

FOLDER = Path(__file__).parent / "packs"
FIELDS = {
    "key": "rule_key",
    "category": "category",
    "applies_to": "applies_to",
    "value": "value",
    "source_url": "source_url",
    "source_page": "source_page",
    "words": "source_words",
    "document_year": "document_year",
}


def _same(rule: Rule, wanted: dict[str, Any]) -> bool:
    return rule.checked_on.isoformat() == wanted["checked_on"] and all(
        getattr(rule, ours) == wanted[theirs] for theirs, ours in FIELDS.items()
    )


def _load(db: Session, pack: dict[str, Any]) -> bool:
    name = pack["school"]
    school = None
    if name:
        school = db.scalar(select(School).where(School.short_name == name["short_name"]))
        if not school:
            school = School(**name)
            db.add(school)
            db.flush()
        school.name = name["name"]
    mine = RulePack.institution_id.is_not_distinct_from(school.id if school else None)
    for rule in pack["rules"]:
        check_value(rule["key"], rule["value"])
        if CATEGORY[rule["key"]] != rule["category"]:
            raise SystemExit(f"{rule['key']} is in the wrong category")
    label = name["short_name"] if name else "common"
    stored = db.scalar(select(RulePack).where(mine, RulePack.version == pack["version"]))
    if stored:
        rows = list(db.scalars(select(Rule).where(Rule.rule_pack_id == stored.id)))
        there = {(r.rule_key, r.applies_to): r for r in rows}
        wanted = {(r["key"], r["applies_to"]): r for r in pack["rules"]}
        if there.keys() != wanted.keys() or not all(_same(there[k], wanted[k]) for k in there):
            raise SystemExit(
                f"The {label} rules changed but still say version {pack['version']}. "
                "Give them a new version, because projects may follow the old ones."
            )
        return False
    newest = db.scalar(select(RulePack).where(mine, RulePack.status == "active"))
    if newest:
        if newest.version > pack["version"]:
            raise SystemExit(f"The {label} rules are older than the ones already in use.")
        newest.status = "retired"
        db.flush()
    made = RulePack(institution_id=school.id if school else None, version=pack["version"])
    made.status = "active"
    db.add(made)
    db.flush()
    for rule in pack["rules"]:
        row = {ours: rule[theirs] for theirs, ours in FIELDS.items()}
        checked = date.fromisoformat(rule["checked_on"])
        db.add(Rule(rule_pack_id=made.id, checked_on=checked, **row))
    return True


def load(owner_url: str, folder: Path = FOLDER) -> int:
    """How many new packs were added. All of them go in, or none."""
    engine = create_engine(owner_url)
    try:
        with Session(engine) as db, db.begin():
            # Two at once would each find nothing and add the same pack.
            db.execute(text("SELECT pg_advisory_xact_lock(hashtext('brains rule packs'))"))
            files = sorted(folder.glob("*.json"))
            return sum(_load(db, json.loads(f.read_text(encoding="utf-8"))) for f in files)
    finally:
        engine.dispose()


if __name__ == "__main__":
    private = OwnerSettings()  # pyright: ignore[reportCallIssue]
    added = load(private.migration_url.get_secret_value())
    sys.stdout.write(f"{added} new rule packs\n")
