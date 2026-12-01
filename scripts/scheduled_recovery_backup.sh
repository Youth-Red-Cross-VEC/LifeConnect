#!/usr/bin/env bash
# Capture an encrypted recovery point in a preapproved window. The site hooks own maintenance mode.
set -euo pipefail
umask 077

: "${LIFECONNECT_BACKUP_DATABASE:?set the source database name}"
: "${LIFECONNECT_BACKUP_CERTIFICATES:?set the verified read-only certificate volume mount}"
: "${LIFECONNECT_BACKUP_SCRATCH:?set the encrypted private scratch directory}"
: "${LIFECONNECT_BACKUP_ARCHIVES:?set the private local archive directory}"
: "${LIFECONNECT_BACKUP_GPG_HOME:?set the public-only GnuPG keyring directory}"
: "${LIFECONNECT_BACKUP_RECIPIENT:?set the verified recovery key fingerprint}"
: "${LIFECONNECT_BACKUP_QUIESCE:?set the executable hook that drains and verifies all writers}"
: "${LIFECONNECT_BACKUP_RESUME:?set the executable hook that restores the pre-backup writer state}"
: "${PGHOST:?set the approved private PostgreSQL host}"
: "${PGPORT:?set the approved private PostgreSQL port}"
: "${PGUSER:?set the dedicated PostgreSQL backup role}"
: "${PGPASSFILE:?set the protected libpq password file path}"

scripts=$(cd -- "$(dirname -- "$0")" && pwd)
[[ -d "$LIFECONNECT_BACKUP_CERTIFICATES" && -d "$LIFECONNECT_BACKUP_SCRATCH" &&
   -d "$LIFECONNECT_BACKUP_ARCHIVES" && -d "$LIFECONNECT_BACKUP_GPG_HOME" && -r "$PGPASSFILE" ]]
[[ "$LIFECONNECT_BACKUP_QUIESCE" = /* && -x "$LIFECONNECT_BACKUP_QUIESCE" &&
   "$LIFECONNECT_BACKUP_RESUME" = /* && -x "$LIFECONNECT_BACKUP_RESUME" ]]
[[ "$LIFECONNECT_BACKUP_DATABASE" =~ ^[A-Za-z_][A-Za-z0-9_]{0,62}$ &&
   "$LIFECONNECT_BACKUP_RECIPIENT" =~ ^([0-9A-F]{40}|[0-9A-F]{64})$ ]]
for tool in python3 gpg pg_dump psql flock; do
    command -v "$tool" >/dev/null
done
gpg --no-options --homedir "$LIFECONNECT_BACKUP_GPG_HOME" --batch --no-tty \
    --list-keys "$LIFECONNECT_BACKUP_RECIPIENT" >/dev/null 2>&1
secret_keys=$(gpg --no-options --homedir "$LIFECONNECT_BACKUP_GPG_HOME" --batch --no-tty \
    --with-colons --list-secret-keys 2>/dev/null)
if [[ "$secret_keys" =~ (^|$'\n')sec: ]]; then
    echo 'The backup keyring must contain public keys only.' >&2
    exit 1
fi

exec 9>"$LIFECONNECT_BACKUP_SCRATCH/.backup.lock"
if ! flock -n 9; then
    echo 'Another scheduled recovery capture owns the lock.' >&2
    exit 1
fi

work=$(mktemp -d "$LIFECONNECT_BACKUP_SCRATCH/point-$(date -u +%Y%m%dT%H%M%SZ)-XXXXXXXX")
point=$(basename -- "$work")
export LIFECONNECT_BACKUP_RUN_DIR="$work"
resume_needed=0
finish() {
    local result=$?
    if (( resume_needed )); then
        if ! "$LIFECONNECT_BACKUP_RESUME" 9>&-; then
            echo 'Recovery capture could not restore the previous writer state. Page Operations.' >&2
            result=1
        fi
    fi
    if (( result != 0 )); then
        printf 'Recovery capture %s failed. Keep its scratch directory isolated.\n' "$point" >&2
    fi
    return "$result"
}
trap finish EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

resume_needed=1
"$LIFECONNECT_BACKUP_QUIESCE" 9>&-
python3 "$scripts/recovery_bundle.py" backup --database "$LIFECONNECT_BACKUP_DATABASE" \
    --certificates "$LIFECONNECT_BACKUP_CERTIFICATES" --output "$work/bundle" --writers-stopped 9>&-
"$LIFECONNECT_BACKUP_RESUME" 9>&-
resume_needed=0

python3 "$scripts/recovery_archive.py" seal --bundle "$work/bundle" \
    --gpg-home "$LIFECONNECT_BACKUP_GPG_HOME" --recipient "$LIFECONNECT_BACKUP_RECIPIENT" \
    --output "$LIFECONNECT_BACKUP_ARCHIVES/$point.lc-recovery.gpg" 9>&-
printf 'Encrypted recovery capture %s complete locally. Await off-site catalog confirmation.\n' "$point"
