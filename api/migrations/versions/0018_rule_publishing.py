"""University rules can be prepared and published from HQ"""

from alembic import op

revision = "0018"
down_revision = "0017"


def upgrade() -> None:
    op.execute("""
-- A project follows the rules that were published before it started, not those being prepared.
ALTER TABLE rule_packs ADD COLUMN published_at timestamptz;
UPDATE rule_packs SET published_at = created_at WHERE status <> 'draft';
-- With uq_rule_packs_version, this also allows only one draft for each school.
ALTER TABLE rule_packs ADD CONSTRAINT ck_rule_packs_draft CHECK (
  (status = 'draft') = (published_at IS NULL) AND (status = 'draft') = (version = 'draft'));

-- Published rules are final: a pack goes from draft to active to retired, and never back.
CREATE FUNCTION brains_rule_pack() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF TG_OP = 'DELETE' THEN
    IF OLD.status = 'draft' THEN RETURN OLD; END IF;
  ELSIF TG_OP = 'INSERT' THEN
    NEW.published_at := CASE WHEN NEW.status <> 'draft' THEN clock_timestamp() END;
    RETURN NEW;
  ELSIF (OLD.status, NEW.status) = ('draft', 'active') THEN
    IF (OLD.id, OLD.institution_id) IS NOT DISTINCT FROM (NEW.id, NEW.institution_id) THEN
      NEW.published_at := clock_timestamp();
      RETURN NEW;
    END IF;
  ELSIF (OLD.status, NEW.status) = ('active', 'retired')
    AND to_jsonb(OLD) - 'status' = to_jsonb(NEW) - 'status' THEN
    RETURN NEW;
  END IF;
  RAISE EXCEPTION 'Published rules cannot change' USING ERRCODE = 'BR001';
END $$;
CREATE TRIGGER t0_rule_pack BEFORE INSERT OR UPDATE OR DELETE ON rule_packs
  FOR EACH ROW EXECUTE FUNCTION brains_rule_pack();
-- The database owner adds whole packs from files. The running app writes only in a draft.
CREATE TRIGGER t0_freeze_child BEFORE INSERT OR UPDATE OR DELETE ON rule_pack_rules
  FOR EACH ROW WHEN (session_user = 'brains_app')
  EXECUTE FUNCTION brains_freeze_child('rule_packs', 'rule_pack_id', 'status', 'active,retired');

-- Only a total, because row security rightly hides each project's settings from HQ.
CREATE FUNCTION brains_projects_following(school uuid) RETURNS bigint LANGUAGE sql STABLE
  SECURITY DEFINER SET search_path = '' AS $$
  SELECT count(*) FROM public.project_settings s JOIN public.projects p ON p.id = s.project_id
  WHERE p.status <> 'deleted' AND (school IS NULL OR s.institution_id = school) $$;
REVOKE ALL ON FUNCTION brains_projects_following(uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION brains_projects_following(uuid) TO brains_app;

GRANT INSERT ON institutions, rule_packs, rule_pack_rules TO brains_app;
GRANT UPDATE (status, version) ON rule_packs TO brains_app;
GRANT DELETE ON rule_packs, rule_pack_rules TO brains_app;
""")


def downgrade() -> None:
    op.execute("""
REVOKE INSERT ON institutions, rule_packs, rule_pack_rules FROM brains_app;
REVOKE UPDATE (status, version) ON rule_packs FROM brains_app;
REVOKE DELETE ON rule_packs, rule_pack_rules FROM brains_app;
DROP FUNCTION brains_projects_following(uuid);
DROP TRIGGER t0_freeze_child ON rule_pack_rules;
DROP TRIGGER t0_rule_pack ON rule_packs;
DROP FUNCTION brains_rule_pack();
DELETE FROM rule_packs WHERE status = 'draft';
ALTER TABLE rule_packs DROP CONSTRAINT ck_rule_packs_draft, DROP COLUMN published_at;
""")
