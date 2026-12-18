#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
BACKUP_SCRIPT="$SCRIPT_DIR/../backup-appdb.sh"
TEST_DIR="$(mktemp -d)"
trap 'rm -rf -- "$TEST_DIR"' EXIT

export DB_FILE="$TEST_DIR/app.db"
export BACKUP_DIR="$TEST_DIR/backups with spaces"
mkdir -p "$BACKUP_DIR"

if command -v sqlite3 >/dev/null 2>&1; then
    sqlite3 "$DB_FILE" 'CREATE TABLE example (value TEXT);'
else
    printf 'backup retention test\n' > "$DB_FILE"
fi
touch -t 200001010000 "$DB_FILE"

for day in 01 02 03; do
    archive="$BACKUP_DIR/app-2001-01-$day-020000.db.gz"
    gzip -c "$DB_FILE" > "$archive"
    # Old backups deliberately have newer mtimes than the database or new backup.
    touch -t 203001010000 "$archive"
done

MAX_BACKUPS=4 bash "$BACKUP_SCRIPT"
backups=("$BACKUP_DIR"/app-*.db.gz)
[[ ${#backups[@]} -eq 4 ]]
newest="${backups[3]}"
gzip -dc "$newest" | cmp - "$DB_FILE"

MAX_BACKUPS=2 bash "$BACKUP_SCRIPT"
backups=("$BACKUP_DIR"/app-*.db.gz)
[[ ${#backups[@]} -eq 2 ]]
[[ ! -e "$BACKUP_DIR/app-2001-01-01-020000.db.gz" ]]
[[ ! -e "$BACKUP_DIR/app-2001-01-02-020000.db.gz" ]]
gzip -dc "${backups[1]}" | cmp - "$DB_FILE"

MAX_BACKUPS=1 bash "$BACKUP_SCRIPT"
backups=("$BACKUP_DIR"/app-*.db.gz)
[[ ${#backups[@]} -eq 1 ]]
[[ ! -e "$BACKUP_DIR/app-2001-01-03-020000.db.gz" ]]
gzip -dc "${backups[0]}" | cmp - "$DB_FILE"

printf 'Backup retention tests passed.\n'
