#!/usr/bin/env bash
# One-time host setup. Run in the Mac Terminal, not an app sandbox.
# Registration tokens are requested just in time and never written to this script.
set -euo pipefail
deploy_home="${CHS_DEPLOY_HOME:-$HOME/Documents/Codex/deploy/chs-channel}"
runner_dir="${CHS_RUNNER_DIR:-$HOME/.local/share/chs-actions-runner}"
export GH_CONFIG_DIR="$deploy_home/github-cli"
export GODEBUG=http2client=0
source "$deploy_home/runner.env"
gh_cli="$(find "$deploy_home/tools" -path '*/bin/gh' -type f -print -quit)"
if [[ -z "$gh_cli" || ! -x "$gh_cli" || ! -f "$runner_dir/config.sh" ]]; then
  echo 'Prepared GitHub CLI / Runner files were not found. Check deployment host paths.' >&2
  exit 1
fi
cd "$runner_dir"
if [[ ! -f .runner ]]; then
  registration_token="$("$gh_cli" api --method POST repos/zx10185252/CHSBackPOCV1/actions/runners/registration-token --jq .token)"
  ./config.sh --unattended --url https://github.com/zx10185252/CHSBackPOCV1 \
    --token "$registration_token" --name chs-channel-poc-mac \
    --labels chs-channel-deploy --work _work
  unset registration_token
fi
# These host settings must also be available to Node-based Actions in the service.
python3 - <<'PY'
from pathlib import Path
import os,json
config=json.loads(Path('.runner').read_text(encoding='utf-8-sig'))
if config.get('gitHubUrl','').rstrip('/') != 'https://github.com/zx10185252/CHSBackPOCV1':
    raise SystemExit('Existing Runner belongs to a different repository; stopping.')
p=Path('.env')
lines=p.read_text().splitlines() if p.exists() else []
lines=[line for line in lines if not line.startswith('NODE_EXTRA_CA_CERTS=')]
lines.append('NODE_EXTRA_CA_CERTS='+os.environ['NODE_EXTRA_CA_CERTS'])
p.write_text('\n'.join(lines)+'\n');p.chmod(0o600)
PY
if [[ ! -f .service ]]; then ./svc.sh install; fi
./svc.sh start
./svc.sh status
printf '\nRunner service configured. Check GitHub Settings > Actions > Runners for Idle.\n'
