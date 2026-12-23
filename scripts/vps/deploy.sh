#!/usr/bin/env bash
# Deploys a commit to the VPS production stack (docs/11-devops/PRODUCTION_VPS.md).
#
#   scripts/vps/deploy.sh                 the newest origin/main
#   scripts/vps/deploy.sh <commit or tag> that one (also how to roll back the code)
#
# Order: back up, build the new images while the old ones keep serving, then switch over. The
# migrate service runs first; if it fails, the new API does not start. The switch takes ~30 s.
set -euo pipefail

cd "$(dirname "$0")/../.."
DC=(docker compose -f docker-compose.yml -f docker-compose.vps.yml)
ref="${1:-origin/main}"

git fetch --quiet --tags origin
previous="$(git rev-parse --short HEAD)"
git checkout --quiet --detach "$ref"
current="$(git rev-parse --short HEAD)"
echo "deploy: $previous -> $current"
echo "$(date -u +%FT%TZ) $previous -> $current" >> deploy-history.log

# No backup on the very first deploy: there is no database yet.
if [ -n "$("${DC[@]}" ps --status running -q postgres 2>/dev/null)" ]; then
  bash scripts/vps/backup.sh
fi

"${DC[@]}" build --pull
"${DC[@]}" up -d --remove-orphans
# nginx reads vps.conf only when it starts, and compose does not notice a change inside that file.
"${DC[@]}" up -d --no-deps --force-recreate nginx

echo "deploy: waiting for /readyz"
for _ in $(seq 1 40); do
  if curl -fsSk -o /dev/null https://localhost/readyz; then
    echo "deploy: $current is live"
    docker image prune -f > /dev/null
    exit 0
  fi
  sleep 5
done

echo "deploy: FAILED, /readyz did not answer within 200 s." >&2
echo "  Look:      docker compose -f docker-compose.yml -f docker-compose.vps.yml logs --tail 100 migrate backend" >&2
echo "  Roll back: bash scripts/vps/deploy.sh $previous" >&2
exit 1
