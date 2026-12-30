#!/bin/sh
# Puts a backup into an empty database: restore.sh newest|db/<name>.dump.age <SHA-256>|unchecked
# The private half of the key is in the file /identity, and never in a setting.
. /opt/backup/store.sh
need BRAINS_RESTORE_URL BRAINS_FILES_URL BRAINS_BACKUP_BUCKET BRAINS_BACKUP_KEY \
  BRAINS_BACKUP_SECRET
connect BRAINS_RESTORE_URL
key=${1:-newest} known=${2:-}
[ "$known" = unchecked ] || printf %s "$known" | grep -Eqx '[0-9a-f]{64}' || {
  echo "Also give the SHA-256 that the backup service wrote in its log, or the word unchecked" >&2
  exit 2
}
ask() { psql --no-psqlrc -XAt --set ON_ERROR_STOP=1 --command "$1"; }

tables=$(ask "SELECT count(*) FROM pg_class
  WHERE relnamespace = 'public'::regnamespace AND relkind = 'r'")
[ "$tables" = 0 ] || { echo "That database is not empty, so nothing was changed" >&2; exit 3; }
roles=$(ask "SELECT count(*) FROM pg_roles
  WHERE rolname IN ('brains_app', 'brains_privacy', 'brains_viewer', 'brains_backup')")
[ "$roles" = 4 ] || { echo "Run api/migrations/roles.sql there first" >&2; exit 4; }

trap 'rm -f found names ours restore.age restore.dump restore.list restore.sql' EXIT
now="db/$(date -u +%Y-%m-%dT%H%M%SZ).dump.age"
if [ "$key" = newest ]; then
  # Names begin with the time. A list holds up to 1000, so it starts at the oldest that is kept.
  start=$(date -u -d "@$(($(date +%s) - 40 * 86400))" +%Y-%m-%dT%H%M%SZ)
  store GET "?list-type=2&prefix=db%2F&start-after=db%2F$start" --fail >found
  if grep -q '<IsTruncated>true' found; then
    echo "The bucket holds far too many files. Someone may have planted them. Name one yourself" >&2
    exit 5
  fi
  tr '<' '\n' <found | sed -n 's/^Key>//p' >names
  # grep says "failed" when it finds nothing, which is fine here.
  grep -x "$NAME" names >ours || true
  odd=$(($(wc -l <names) - $(wc -l <ours)))
  late=$(($(awk -v now="$now" '$0 > now' ours | wc -l)))
  [ "$odd" = 0 ] || echo "WARNING: $odd files in the bucket have a name that we never give" >&2
  [ "$late" = 0 ] || echo "WARNING: $late backups say they are from the future" >&2
  key=$(awk -v now="$now" '$0 <= now' ours | sort | tail -1)
  [ -n "$key" ] || { echo "There is no backup" >&2; exit 5; }
fi
printf '%s\n' "$key" | grep -qx "$NAME" && printf '%s\n' "$key" |
  awk -v now="$now" '{ exit !($0 <= now) }' || { echo "That is no backup of ours" >&2; exit 5; }

store GET "$key" --fail --output restore.age --dump-header found
sum=$(sum_of restore.age)
at=${key#db/} at=${at%.dump.age}
echo "Backup:   $key"
echo "Made at:  $at by its name, saved $(sed -n 's/^[Ll]ast-[Mm]odified: //p' found | tr -d '\r') by the store"
echo "Size:     $(($(wc -c <restore.age))) bytes"
echo "SHA-256:  $sum"
if [ "$known" = unchecked ]; then
  echo "WARNING: nobody checked that this is the file that our backup service made" >&2
elif [ "$known" != "$sum" ]; then
  echo "This is NOT the file that was written down. Nothing was changed" >&2
  exit 6
fi
printf 'Type yes to put it into the database %s at %s: ' "$PGDATABASE" "$PGHOST"
read -r answer || answer=
[ "$answer" = yes ] || { echo "Nothing was changed" >&2; exit 7; }

age --decrypt --identity /identity --output restore.dump restore.age
# Every database is born with the schema "public", so only its rights are restored.
pg_restore --list restore.dump | grep -v ' SCHEMA - public ' >restore.list
# All or nothing. The new database belongs to whoever restores it. In the same step it ends every
# sign-in and every emailed link, because some were ended after this backup.
pg_restore --no-owner --use-list=restore.list --file=restore.sql restore.dump
cat >>restore.sql <<'SQL'
UPDATE public.sessions SET revoked_at = now() WHERE revoked_at IS NULL;
UPDATE public.one_time_tokens SET used_at = now() WHERE used_at IS NULL;
SQL
psql --no-psqlrc --quiet --single-transaction --set ON_ERROR_STOP=1 --output /dev/null \
  --file restore.sql
cat <<WORDS

Restored $key

*** STOP. DO NOT OPEN BRAINS YET. ***
This is BRAINS as it was at $at. What came later is not in it:
people deleted since then are BACK, and bans made since then are GONE.
Everyone is signed out. A password changed since then is the old one again.
Now start only worker-slow on this database, and run in it:

  python -m modules.hq.replay $at

Read what it shows. Then run it again with yes behind it.
WORDS
