#!/usr/bin/env bash
# The only thing the GitHub Actions deploy key may run on the server (forced command).
#
# Installed in ~avn/.ssh/authorized_keys as
#   command="bash /opt/avn/scripts/vps/deploy-gate.sh",no-port-forwarding,no-agent-forwarding,no-pty,no-X11-forwarding,no-user-rc ssh-ed25519 AAAA... github-actions-deploy
# (docs/11-devops/ORACLE_SERVER_RUNBOOK.md, section 12). sshd puts what the client asked to run
# in SSH_ORIGINAL_COMMAND; this script accepts only:
#
#   deploy <ref>        ref = main, a tag, or a commit hash; it must be on origin/main
#   rollback [commit]   a commit that was live before (in deploy-history.log);
#                       no commit = undo the last deploy (go back to the commit before it)
#
# The deploy runs in its own session with its output in ~/deploy-logs/, so it finishes even if
# the GitHub runner disconnects; this script streams that log and exits with deploy.sh's code.
set -euo pipefail

refuse() {
  echo "deploy-gate: refused: $*" >&2
  echo "deploy-gate: allowed: 'deploy <main|tag|commit>' or 'rollback [commit]'" >&2
  exit 2
}

request="${SSH_ORIGINAL_COMMAND:-}"
[ -n "$request" ] || refuse "no command (this key cannot open a shell)"
[ "${#request}" -le 120 ] || refuse "command too long"
case "$request" in
  *[!A-Za-z0-9._\ -]*) refuse "unexpected characters" ;;
esac
read -r action ref extra <<< "$request"
[ -z "${extra:-}" ] || refuse "too many words"
ref="${ref:-}"

cd "$(dirname "$0")/../.."
history_file="$PWD/deploy-history.log"

# One deploy at a time. The lock is inherited by deploy.sh and released when it ends.
exec 9> "${TMPDIR:-/tmp}/avn-deploy.lock"
flock -n 9 || { echo "deploy-gate: another deploy is running; try again when it has finished" >&2; exit 3; }

git fetch --quiet --tags origin

# Full commit hash of a ref, or empty.
resolve() { git rev-parse --verify --quiet "$1^{commit}" || true; }

case "$action" in
  deploy)
    [ -n "$ref" ] || refuse "deploy needs main, a tag or a commit hash"
    if [ "$ref" = main ]; then
      target="$(resolve origin/main)"
    elif [[ "$ref" =~ ^[0-9a-f]{7,40}$ ]]; then
      target="$(resolve "$ref")"
    elif [[ "$ref" =~ ^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$ ]] && git show-ref --verify --quiet "refs/tags/$ref"; then
      target="$(resolve "refs/tags/$ref")"
    else
      refuse "'$ref' is not main, a tag or a commit hash"
    fi
    [ -n "$target" ] || refuse "'$ref' is not a commit in origin"
    git merge-base --is-ancestor "$target" origin/main || refuse "'$ref' is not on main"
    ;;
  rollback)
    [ -s "$history_file" ] || refuse "no deploy history yet"
    echo "deploy-gate: recent deploys (time, before -> after):"
    tail -n 10 "$history_file"
    if [ -z "$ref" ]; then
      ref="$(awk 'END { print $2 }' "$history_file")"
      echo "deploy-gate: no commit given: undoing the last deploy, back to $ref"
    fi
    [[ "$ref" =~ ^[0-9a-f]{7,40}$ ]] || refuse "rollback needs a commit hash"
    target="$(resolve "$ref")"
    [ -n "$target" ] || refuse "'$ref' is not a commit in this checkout"
    was_live=""
    while read -r _ _ _ after; do
      if [ -n "$after" ] && [ "$(resolve "$after")" = "$target" ]; then was_live=yes; break; fi
    done < "$history_file"
    [ -n "$was_live" ] || refuse "'$ref' was never live (not in deploy-history.log)"
    ;;
  *)
    refuse "unknown command '$action'"
    ;;
esac

log_dir="$HOME/deploy-logs"
mkdir -p "$log_dir"
log="$log_dir/$(date -u +%Y%m%dT%H%M%SZ)-$action-${target:0:12}.log"
: > "$log"
echo "deploy-gate: $action $target (log on the server: $log)"

setsid bash scripts/vps/deploy.sh "$target" >> "$log" 2>&1 < /dev/null &
pid=$!
tail -n +1 -f --pid="$pid" "$log" || true
status=0
wait "$pid" || status=$?
find "$log_dir" -name '*.log' -mtime +60 -delete 2>/dev/null || true
echo "deploy-gate: deploy.sh exited with $status"
exit "$status"
