#!/usr/bin/env bash
# Deploys a commit to the VPS production stack (docs/11-devops/PRODUCTION_VPS.md).
#
#   scripts/vps/deploy.sh                 the newest origin/main
#   scripts/vps/deploy.sh <commit or tag> that one (also how to roll back the code)
#
# Order: back up, build the new images, migrate, restart the workers, then replace the API and the
# shop one at a time. The new container starts next to the old one, and the old one stops only once
# the new one is healthy, so the shop keeps answering. If a step fails, the old API and shop stay up.
# Old code therefore runs on the migrated database for a moment: docs/11-devops/PRODUCTION_VPS.md,
# "Every later release", says what that asks of a migration.
set -euo pipefail

cd "$(dirname "$0")/../.."
DC=(docker compose -f docker-compose.yml -f docker-compose.vps.yml)
ref="${1:-origin/main}"

git fetch --quiet --tags origin
# The commit to go back to: the last one that went live. After a failed deploy the checkout (HEAD) is
# the broken commit; deploy-unfinished then still names the live one. A deploy that succeeds removes it.
[ -s deploy-unfinished ] || git rev-parse --short HEAD > deploy-unfinished
previous="$(cat deploy-unfinished)"
git checkout --quiet --detach "$ref"
current="$(git rev-parse --short HEAD)"
echo "deploy: $previous -> $current"
echo "$(date -u +%FT%TZ) $previous -> $current" >> deploy-history.log

# No backup on the very first deploy: there is no database yet.
if [ -n "$("${DC[@]}" ps --status running -q postgres 2>/dev/null)" ]; then
  bash scripts/vps/backup.sh
fi

running() { [ -n "$("${DC[@]}" ps --status running -q "$1" 2>/dev/null)" ]; }

# The containers that belong to a service. "ps -a" also lists what a "docker compose run" without --rm
# left behind; counting one of those would start a container too many.
containers() {
  local id
  for id in $("${DC[@]}" ps -aq "$1"); do
    if [ "$(docker inspect -f '{{index .Config.Labels "com.docker.compose.oneoff"}}' "$id")" != True ]; then
      echo "$id"
    fi
  done
}

# Starts a new container of a service beside the old one and stops the old one when the new one is
# healthy. nginx tries the other container when one does not answer (vps.conf).
replace() {
  local service="$1" already="$2" old new state="" count
  old="$(containers "$service")"
  count="$(wc -w <<< "$old")"
  echo "deploy: $service: starting the new one beside the old one"
  "${DC[@]}" up -d --no-deps --no-recreate --scale "$service=$((count + 1))" "$service"
  new="$(containers "$service" | grep -vxF "$old")"
  for _ in $(seq 1 "$HEALTH_TRIES"); do
    # A service without a health check (an older commit, on a rollback) counts once it runs.
    state="$(docker inspect -f '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' "$new")"
    case "$state" in healthy | running) break ;; esac
    # It crashed and Docker started it again: no use waiting.
    if [ "$(docker inspect -f '{{.RestartCount}}' "$new")" != 0 ]; then state=crashing; break; fi
    sleep 2
  done
  case "$state" in
    healthy | running) ;;
    *)
      echo "deploy: FAILED, the new $service is '$state'. Its last lines:" >&2
      docker logs --tail 50 "$new" >&2 || true
      docker rm -f "$new" > /dev/null
      echo "deploy: the old $service still serves, but $already are new. Roll back: bash scripts/vps/deploy.sh $previous" >&2
      return 1
      ;;
  esac
  # Longer than gunicorn's 30 s for finishing the requests it is working on.
  # shellcheck disable=SC2086 # one argument per container
  docker stop -t 40 $old > /dev/null
  # shellcheck disable=SC2086
  docker rm $old > /dev/null
  echo "deploy: $service: replaced"
}
HEALTH_TRIES="${HEALTH_TRIES:-90}" # 2 s each

"${DC[@]}" build --pull
if running backend && running frontend && running nginx; then
  "${DC[@]}" run --rm --no-deps -T migrate
  # Workers first: the new API may queue a job that the old worker does not know.
  mapfile -t others < <("${DC[@]}" config --services | grep -vxE 'migrate|backend|frontend|nginx')
  "${DC[@]}" up -d --no-deps "${others[@]}"
  replace backend "the database and the workers"
  replace frontend "the database, the workers and the API"
  "${DC[@]}" up -d --no-deps --remove-orphans nginx
else
  # The first deploy, or the stack is down: nothing to keep running.
  "${DC[@]}" up -d --remove-orphans
fi
# nginx reads its files only when it starts, and compose does not notice a change inside them. The
# container keeps seeing the files it started with, because git writes a changed file anew. Only then
# restart it: that takes about a second.
sees() { "${DC[@]}" exec -T nginx cat "$1" < /dev/null | cmp -s - "$2"; }
if ! sees /etc/nginx/templates/default.conf.template infrastructure/nginx/vps.conf ||
  ! sees /docker-entrypoint.d/15-shop-host.envsh infrastructure/nginx/nginx-shop-host.envsh; then
  echo "deploy: nginx: its settings changed, restarting it"
  "${DC[@]}" up -d --no-deps --force-recreate nginx
fi

echo "deploy: waiting for /readyz"
for _ in $(seq 1 40); do
  if curl -fsSk -o /dev/null https://localhost/readyz; then
    rm -f deploy-unfinished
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
