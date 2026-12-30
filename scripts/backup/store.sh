# Shared by the other files here. No key or password is ever part of a command, where others could
# read it.
set -eu
set -o pipefail
umask 077

NAME='db/[0-9]\{4\}-[0-9][0-9]-[0-9][0-9]T[0-9]\{6\}Z\.dump\.age'

need() {
  for name in "$@"; do
    eval "value=\${$name:-}"
    [ -n "$value" ] || { echo "$name is missing" >&2; exit 2; }
  done
}

# only NAMES: stops if this service was given any other of our settings, or a key of a supplier.
only() {
  for name in $(awk 'BEGIN { for (n in ENVIRON) if (ENVIRON[n] != "") print n }' | sort); do
    case $name in
      BRAINS_* | MODAL_TOKEN_* | ANTHROPIC_* | DATABASE_URL | REDIS_URL) ;;
      RAILWAY_PUBLIC_DOMAIN | RAILWAY_TCP_PROXY_DOMAIN) ;;
      *) continue ;;
    esac
    case " $* " in
      *" $name "*) ;;
      *) echo "$name does not belong to this service. Remove it here" >&2; exit 2 ;;
    esac
  done
}

# store METHOD KEY [more options for curl]: one request to the backup bucket.
store() {
  method=$1 key=$2
  shift 2
  printf 'user = "%s:%s"\n' "$BRAINS_BACKUP_KEY" "$BRAINS_BACKUP_SECRET" |
    curl --config - --silent --show-error --max-time 3000 --aws-sigv4 "aws:amz:us-east-1:s3" \
      --request "$method" "$@" "$BRAINS_FILES_URL/$BRAINS_BACKUP_BUCKET/$key"
}

# connect SETTING: the Postgres tools then use that database. They read it from the environment.
connect() {
  eval "url=\${$1}"
  wrong() { echo "$setting $1" >&2; exit 2; }
  setting=$1
  case $url in
    postgresql://*@*/* | postgresql+psycopg://*@*/*) ;;
    *) wrong 'must look like postgresql://role:password@server/database' ;;
  esac
  url=${url#*://}
  login=${url%%@*} rest=${url#*@}
  place=${rest%%/*} rest=${rest#*/}
  options=
  case $rest in *\?*) options=${rest#*\?} ;; esac
  export PGUSER="${login%%:*}" PGPASSWORD="${login#*:}" PGDATABASE="${rest%%\?*}"
  export PGHOST="${place%%:*}" PGPORT=5432
  case $place in *:*) PGPORT=${place##*:} ;; esac
  # Anything else would have to be translated first.
  case "$PGUSER$PGPASSWORD$PGDATABASE$PGHOST$PGPORT" in
    *[!A-Za-z0-9_.~-]*) wrong 'may hold only letters, digits and _ . ~ -' ;;
  esac
  case $options in
    'sslmode=verify-full&sslrootcert=system') export PGSSLMODE=verify-full PGSSLROOTCERT=system ;;
    # A name without a dot is a container beside this one, as in our own tests.
    '') case $PGHOST in *.*) wrong 'must end in ?sslmode=verify-full&sslrootcert=system' ;; esac ;;
    *) wrong 'must end in ?sslmode=verify-full&sslrootcert=system' ;;
  esac
}

sum_of() { sha256sum "$1" | cut -d' ' -f1; }
