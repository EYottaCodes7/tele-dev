#!/usr/bin/env bash
# Dump the database to ./backups/teledev-<timestamp>.sql.gz. Run from the repo root.
set -euo pipefail
mkdir -p backups
f="backups/teledev-$(date +%Y%m%d-%H%M%S).sql.gz"
docker compose exec -T db pg_dump -U teledev teledev | gzip > "$f"
echo "Wrote $f"
# keep the 14 newest
ls -1t backups/teledev-*.sql.gz | tail -n +15 | xargs -r rm --
