#!/usr/bin/env bash
# Restore a dump into the running database. DESTROYS current data. Usage: scripts/restore.sh backups/file.sql.gz
set -euo pipefail
[ $# -eq 1 ] || { echo "usage: $0 <dump.sql.gz>"; exit 1; }
read -r -p "This replaces ALL current data. Type 'restore' to continue: " a
[ "$a" = "restore" ] || exit 1
docker compose exec -T db psql -U teledev -d postgres -c "DROP DATABASE teledev;" -c "CREATE DATABASE teledev OWNER teledev;"
gunzip -c "$1" | docker compose exec -T db psql -U teledev -d teledev
