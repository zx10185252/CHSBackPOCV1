#!/usr/bin/env bash
# Shared entry point for GitHub Actions and future GitLab Runner shell jobs.
set -euo pipefail
cd "$(dirname "$0")/.."
deploy_home="${CHS_DEPLOY_HOME:-$HOME/Documents/Codex/deploy/chs-channel}"
if [[ ! -f "$deploy_home/runner.env" ]]; then
  echo "Missing deployment host configuration: $deploy_home/runner.env" >&2
  exit 1
fi
# Host-owned settings: JDK, trust store, Docker context/socket; never source PR files.
source "$deploy_home/runner.env"
case "${1:-}" in
  build)
    revision="$(git rev-parse HEAD)"
    python3 scripts/ci-test.py ./gradlew --no-daemon test bootJar
    docker build --build-arg "VCS_REF=$revision" -t "chs-channel-backend:$revision" .
    ;;
  deploy)
    revision="$(git rev-parse HEAD)"
    python3 scripts/deploy-was.py --image "chs-channel-backend:$revision" \
      --env-file "$deploy_home/.env.was" --state-dir "$deploy_home/state"
    ;;
  *) echo "Usage: scripts/pipeline.sh {build|deploy}" >&2; exit 2 ;;
esac
