"""Run Gradle tests against an isolated, temporary MariaDB DB/account, then remove it.

Usage: python3 scripts/test-mariadb.py [Gradle command and arguments ...]
Default command: ./gradlew --no-daemon test bootJar
Requires the existing local chs-mariadb container. Application/EIMS DBs are untouched.
"""
import os
from pathlib import Path
import secrets
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
DOCKER = "/usr/local/bin/docker"


def admin(sql):
    script = ('MYSQL_PWD="$MARIADB_ROOT_PASSWORD" exec mariadb --no-defaults '
              '--protocol=SOCKET -uroot --default-character-set=utf8mb4')
    result = subprocess.run([DOCKER, "exec", "-i", "chs-mariadb", "sh", "-c", script],
                            input=sql, text=True, capture_output=True)
    if result.returncode:
        raise RuntimeError("MariaDB test database provisioning/cleanup failed")


def main():
    suffix = secrets.token_hex(6)
    database, user, password = "chs_test_" + suffix, "ct_" + suffix, secrets.token_urlsafe(32)
    try:
        admin(f"CREATE DATABASE `{database}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"
              f"CREATE USER '{user}'@'%' IDENTIFIED BY '{password}';"
              f"GRANT ALL PRIVILEGES ON `{database}`.* TO '{user}'@'%';")
        env = dict(os.environ, TEST_DB_URL=f"jdbc:mariadb://127.0.0.1:3306/{database}",
                   TEST_DB_USER=user, TEST_DB_PASSWORD=password)
        command = sys.argv[1:] or ["./gradlew", "--no-daemon", "test", "bootJar"]
        return subprocess.run(command, cwd=ROOT, env=env).returncode
    finally:
        admin(f"DROP DATABASE IF EXISTS `{database}`; DROP USER IF EXISTS '{user}'@'%';")


if __name__ == "__main__":
    raise SystemExit(main())
