---
name: brains-database-change
description: "Checklist for any BRAINS table, column, constraint, index, permission or migration. Use before editing models.py or api/migrations/."
---

# A BRAINS database change

Sources: `docs/DATABASE.md` 2, 6 to 10 and 13. `docs/ADMIN.md` 5 lists additions that are not in `docs/schema.sql`.

1. Read the table's entry in `docs/DATABASE.md` 14 and its SQL in `docs/schema.sql`.
2. Check that no other migration is being written. One at a time.
3. Follow the common rules: UUIDv7, `timestamptz`, text with a check, `project_id` in every inside link.
4. Generate the migration, then read every line. Alembic misses triggers, permissions and row security.
5. Add permissions and row security in the same migration as the table.
6. Put `project_id` first in indexes on large tables.
7. Make it work with the old and the new code. Remove old columns in a later release.
8. Update `docs/DATABASE.md`.

**Done when**
- [ ] It builds from an empty database and upgrades from the last version.
- [ ] Models and database match.
- [ ] As `brains_app`, one project cannot read, change or link to another, and no project set means no rows.
- [ ] Frozen and add-only tables refuse changes.
- [ ] The slowest new query was measured with row security on.
