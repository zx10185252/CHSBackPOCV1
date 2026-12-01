#!/usr/bin/env python3
"""Run tests in a disposable MariaDB container, never against application databases."""
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
DOCKER = shutil.which('docker') or '/usr/local/bin/docker'


def docker(*args, **kwargs):
    return subprocess.run([DOCKER, *args], check=True, text=True, **kwargs)


def main():
    name = 'chs-ci-' + secrets.token_hex(6)
    password = secrets.token_urlsafe(32)
    with tempfile.TemporaryDirectory(prefix='chs-ci-') as folder:
        env_file = Path(folder) / 'mariadb.env'
        env_file.write_text(f'MARIADB_ROOT_PASSWORD={secrets.token_urlsafe(32)}\n'
                            f'MARIADB_DATABASE=chs_ci\nMARIADB_USER=chs_ci\nMARIADB_PASSWORD={password}\n')
        env_file.chmod(0o600)
        try:
            docker('run', '-d', '--name', name, '--env-file', str(env_file),
                   '-p', '127.0.0.1::3306', '--health-cmd',
                   'healthcheck.sh --connect --innodb_initialized', '--health-interval', '2s',
                   '--health-timeout', '3s', '--health-retries', '60', 'mariadb:11.8',
                   stdout=subprocess.DEVNULL)
            deadline = time.monotonic() + 150
            while True:
                info = json.loads(docker('inspect', name, capture_output=True).stdout)[0]
                health = info['State'].get('Health', {}).get('Status')
                if health == 'healthy':
                    break
                if info['State']['Status'] in ('dead', 'exited') or time.monotonic() > deadline:
                    raise RuntimeError('Disposable CI MariaDB did not become healthy')
                time.sleep(2)
            port = info['NetworkSettings']['Ports']['3306/tcp'][0]['HostPort']
            env = dict(os.environ, TEST_DB_URL=f'jdbc:mariadb://127.0.0.1:{port}/chs_ci',
                       TEST_DB_USER='chs_ci', TEST_DB_PASSWORD=password,
                       SPRING_PROFILES_ACTIVE='test', MARIADB_PASSWORD=password)
            command = sys.argv[1:] or ['./gradlew', '--no-daemon', 'test', 'bootJar']
            return subprocess.run(command, cwd=ROOT, env=env).returncode
        finally:
            # Only this randomly named test container and its anonymous volumes are removed.
            subprocess.run([DOCKER, 'rm', '-fv', name], stdout=subprocess.DEVNULL, check=False)


if __name__ == '__main__':
    raise SystemExit(main())
