#!/usr/bin/env bash
# Backs up the VPS production stack: the database and the uploaded files (docs/11-devops/PRODUCTION_VPS.md).
# Run from cron every 4 hours and by deploy.sh before every deploy.
#
# Settings, optional, in /etc/default/avn-backup:
#   BACKUP_DIR=/var/backups/avn       where the copies are kept on this server
#   BACKUP_KEEP_DAYS=14               local copies older than this are deleted
#   RCLONE_REMOTE=offsite:avn-backups copy every backup there as well (rclone config name:bucket)
set -euo pipefail

[ -f /etc/default/avn-backup ] && . /etc/default/avn-backup
BACKUP_DIR="${BACKUP_DIR:-/var/backups/avn}"
BACKUP_KEEP_DAYS="${BACKUP_KEEP_DAYS:-14}"
RCLONE_REMOTE="${RCLONE_REMOTE:-}"

cd "$(dirname "$0")/../.."
DC=(docker compose -f docker-compose.yml -f docker-compose.vps.yml)

umask 077
mkdir -p "$BACKUP_DIR"
stamp="$(date -u +%Y%m%dT%H%M%SZ)"
db="$BACKUP_DIR/db-$stamp.dump"
files="$BACKUP_DIR/files-$stamp.tgz"

# Database, in pg_dump's own format (restore with pg_restore). Written under another name first,
# so a half-written file never looks like a backup.
"${DC[@]}" exec -T postgres sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' > "$db.part"
# A dump pg_restore cannot read is no backup.
"${DC[@]}" exec -T postgres pg_restore --list < "$db.part" > /dev/null
mv "$db.part" "$db"

# Uploaded files: private ones (3D models, documents) and public media.
"${DC[@]}" exec -T backend tar -C /app -czf - private_storage media > "$files.part"
mv "$files.part" "$files"

echo "backup: $db ($(du -h "$db" | cut -f1)), $files ($(du -h "$files" | cut -f1))"

if [ -n "$RCLONE_REMOTE" ]; then
  rclone copy "$db" "$RCLONE_REMOTE"
  rclone copy "$files" "$RCLONE_REMOTE"
  echo "backup: copied to $RCLONE_REMOTE"
else
  echo "backup: WARNING no RCLONE_REMOTE, the copies are only on this server" >&2
fi

# For the alert when no backup succeeded for 10 hours (common/tasks.py). It must not fail a backup.
"${DC[@]}" exec -T backend python manage.py note_backup < /dev/null \
  || echo "backup: WARNING could not note this backup for the alert" >&2

find "$BACKUP_DIR" -maxdepth 1 -type f \( -name 'db-*.dump' -o -name 'files-*.tgz' \) \
  -mtime +"$BACKUP_KEEP_DAYS" -delete
