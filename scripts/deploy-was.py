#!/usr/bin/env python3
"""Deploy a locally available immutable image and restore the previous container on failure.

The runtime env and deployment state live outside the Git/runner checkout. Both GitHub
Actions and GitLab CI can invoke this script. No DB container or volume is recreated.
"""
import argparse
import fcntl
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def run(*args, env=None, capture=False):
    return subprocess.run(list(args), env=env, check=True, text=True,
                          stdout=subprocess.PIPE if capture else None)


def deploy(image, env_file, state_dir, compose_file):
    docker = shutil.which('docker') or '/usr/local/bin/docker'
    state_dir.mkdir(parents=True, exist_ok=True)
    env_file = env_file.resolve(strict=True)
    compose_file = compose_file.resolve(strict=True)
    active = state_dir / 'active-compose.yml'
    state_file = state_dir / 'release.json'

    def compose(file, target, *args, capture=False):
        env = dict(os.environ, CHS_IMAGE=target)
        return run(docker, 'compose', '--project-name', 'chs-poc-was', '--env-file', str(env_file),
                   '-f', str(file), *args, env=env, capture=capture)

    def up(file, target):
        compose(file, target, 'up', '-d', '--no-build', '--pull', 'never', '--wait', '--wait-timeout', '120')
        cid = compose(file, target, 'ps', '--quiet', 'channel-was', capture=True).stdout.strip()
        if not cid:
            raise RuntimeError('Channel WAS container not found after deployment')
        for path in ('/', '/api/v1/upbit-lounge/onboarding', '/api/v1/terms/UPBIT-USE-001'):
            run(docker, 'exec', cid, 'curl', '--fail', '--silent', '--show-error', '--max-time', '10',
                '--output', '/dev/null', 'http://127.0.0.1:8080' + path)
        return cid

    with (state_dir / 'deploy.lock').open('a') as lock:
        # Also serialize manual executions, independently of CI provider concurrency settings.
        fcntl.flock(lock, fcntl.LOCK_EX)
        run(docker, 'image', 'inspect', image, capture=True)
        compose(compose_file, image, 'config', '--quiet')
        previous_compose = active if active.exists() else compose_file
        old_cid = compose(previous_compose, image, 'ps', '--all', '--quiet', 'channel-was', capture=True).stdout.strip()
        old_image = None
        if old_cid:
            old_image = run(docker, 'inspect', old_cid, '--format', '{{.Image}}', capture=True).stdout.strip()
        with tempfile.TemporaryDirectory(prefix='release-', dir=state_dir) as folder:
            candidate = Path(folder) / 'compose.yml'
            backup = Path(folder) / 'previous.yml'
            shutil.copyfile(compose_file, candidate)
            shutil.copyfile(previous_compose, backup)
            try:
                cid = up(candidate, image)
            except (Exception, KeyboardInterrupt):
                print('Deployment failed; restoring previous WAS image.', file=sys.stderr)
                if old_image:
                    try:
                        up(backup, old_image)
                        print('Previous WAS restored. Deployment remains failed.', file=sys.stderr)
                    except (Exception, KeyboardInterrupt):
                        print('ROLLBACK FAILED. Inspect the WAS container manually.', file=sys.stderr)
                else:
                    print('No previous WAS exists; rollback is unavailable.', file=sys.stderr)
                raise
            # Preserve the previous image by immutable ID; tags may be reused by manual builds.
            previous_state = {'image': old_image} if old_image else None
            if old_image:
                shutil.copyfile(backup, state_dir / 'previous-compose.yml')
            shutil.copyfile(candidate, active)
            image_id = run(docker, 'inspect', cid, '--format', '{{.Image}}', capture=True).stdout.strip()
            staged = state_file.with_suffix('.tmp')
            staged.write_text(json.dumps({'image': image, 'image_id': image_id, 'previous': previous_state}, indent=2) + '\n')
            staged.replace(state_file)
            print('WAS deployment healthy (HTTP console, onboarding, MariaDB terms query).')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--image', required=True)
    parser.add_argument('--env-file', required=True, type=Path)
    parser.add_argument('--state-dir', required=True, type=Path)
    parser.add_argument('--compose-file', type=Path, default=ROOT / 'compose.was.yml')
    args = parser.parse_args()
    def interrupted(*_):
        raise KeyboardInterrupt()
    signal.signal(signal.SIGTERM, interrupted)
    deploy(args.image, args.env_file, args.state_dir, args.compose_file)


if __name__ == '__main__':
    main()
