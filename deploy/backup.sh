#!/usr/bin/env bash
#
# Creates a consistent backup of the CommonLinks data as a tar.gz archive.
#
# Installed by deploy/install.sh to /usr/local/sbin/commonlinks-backup and run
# every night by commonlinks-backup.timer.
#
#   sudo commonlinks-backup                 -> /var/backups/commonlinks/
#   sudo commonlinks-backup /mnt/nas/backup -> other target directory
#
# Archives older than KEEP_DAYS (default 30) are deleted from the target directory.
# Restore: see docs/installation.md, section "Backup und Restore".

set -euo pipefail

readonly DATA_DIR=/srv/commonlinks
readonly BACKUP_DIR=${1:-/var/backups/commonlinks}
readonly KEEP_DAYS=${KEEP_DAYS:-30}

if [[ $EUID -ne 0 ]]; then
  echo "Fehler: bitte als root ausführen (sudo)" >&2
  exit 1
fi

staging=$(mktemp -d)
trap 'rm -rf "$staging"' EXIT

install -d -m 0700 "$BACKUP_DIR"

# SQLite: use the online backup API, which gives a consistent copy even while
# the service is writing. A plain file copy could catch a half-written state.
if [[ -f $DATA_DIR/commonlinks.db ]]; then
  python3 - "$DATA_DIR/commonlinks.db" "$staging/commonlinks.db" <<'PYTHON'
import sqlite3
import sys

source = sqlite3.connect(f"file:{sys.argv[1]}?mode=ro", uri=True)
target = sqlite3.connect(sys.argv[2])
source.backup(target)
target.close()
source.close()
PYTHON
fi

# links.json is always replaced atomically by the app, so a copy is consistent.
if [[ -f $DATA_DIR/links.json ]]; then
  cp -p "$DATA_DIR/links.json" "$staging/"
fi
if [[ -d $DATA_DIR/logos ]]; then
  cp -Rp "$DATA_DIR/logos" "$staging/"
fi

archive="$BACKUP_DIR/commonlinks-$(date +%Y%m%d-%H%M%S).tar.gz"
tar -czf "$archive" -C "$staging" .
chmod 0600 "$archive"

find "$BACKUP_DIR" -maxdepth 1 -name 'commonlinks-*.tar.gz' -mtime +"$KEEP_DAYS" -delete

echo "Backup erstellt: $archive"
