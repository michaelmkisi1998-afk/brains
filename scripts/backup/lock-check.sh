#!/bin/sh
# Proves on the real bucket that the backup key cannot delete or replace a backup.
. /opt/backup/store.sh
need BRAINS_FILES_URL BRAINS_BACKUP_BUCKET BRAINS_BACKUP_KEY BRAINS_BACKUP_SECRET
key="check/$(date -u +%Y-%m-%dT%H%M%SZ)"
send() { store "$@" --output /dev/null --write-out '%{http_code}'; }
printf 'one' >one
printf 'two' >two
saved=$(send PUT "$key" --upload-file one)
replaced=$(send PUT "$key" --upload-file two)
deleted=$(send DELETE "$key")
echo "Saved: $saved (200 is right). Replaced: $replaced, deleted: $deleted (409 is right for both)"
[ "$saved $replaced $deleted" = "200 409 409" ]
