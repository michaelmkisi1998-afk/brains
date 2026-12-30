#!/bin/sh
# Copies the database to the backup bucket, encrypted before it touches a disk.
# This server has only the public half of the key, so it cannot read its own backups.
. /opt/backup/store.sh
ours='BRAINS_BACKUP_URL BRAINS_BACKUP_RECIPIENT BRAINS_FILES_URL BRAINS_BACKUP_BUCKET
  BRAINS_BACKUP_KEY BRAINS_BACKUP_SECRET BRAINS_API_URL BRAINS_SCHEDULE_SECRET'
need $ours
only $ours
case $BRAINS_BACKUP_RECIPIENT in
  age1*) ;; # Not repeated below: it may be the private half, pasted by mistake.
  *) echo "BRAINS_BACKUP_RECIPIENT must be the public half of the key, which starts with age1" >&2; exit 2 ;;
esac
# The site does not pass this on, and the secret must not travel over the internet.
server=${BRAINS_API_URL#http://} server=${server%%[:/]*}
case $BRAINS_API_URL@$server in
  http://*@*.internal) ;;
  *) echo "BRAINS_API_URL must be the API's private address" >&2; exit 2 ;;
esac
connect BRAINS_BACKUP_URL
[ "$PGUSER" = brains_backup ] || { echo "BRAINS_BACKUP_URL must use the role brains_backup" >&2; exit 2; }

key="db/$(date -u +%Y-%m-%dT%H%M%SZ).dump.age"
trap 'rm -f backup.age' EXIT
pg_dump --format=custom --schema=public |
  age --encrypt --recipient "$BRAINS_BACKUP_RECIPIENT" >backup.age

sum=$(sum_of backup.age) size=$(($(wc -c <backup.age)))
# The store checks the sum, and never replaces a file that is there.
store PUT "$key" --fail --upload-file backup.age \
  --header "x-amz-content-sha256: $sum" --header "If-None-Match: *" --output /dev/null
echo "Saved $key, $size bytes, SHA-256 $sum"

# HQ shows the time, and the owner gets an email if this has not come for 26 hours. The sum is
# written down there too, away from the bucket, so that a planted backup is noticed.
printf 'header = "x-schedule-secret: %s"\n' "$BRAINS_SCHEDULE_SECRET" |
  curl --config - --silent --show-error --fail --retry 5 --retry-delay 15 --retry-connrefused \
    --max-time 60 --request POST --output /dev/null --header 'content-type: application/json' \
    --data "{\"name\": \"$key\", \"bytes\": $size, \"sha256\": \"$sum\"}" \
    "$BRAINS_API_URL/api/internal/backup-made"
