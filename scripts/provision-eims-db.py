"""Provision only the EIMS database/account in the existing local MariaDB container.

Run with Python 3 from any directory. Credentials are generated once in .env.eims.
No existing application tables, data, or account passwords are replaced.
"""
import os
from pathlib import Path
import re
import secrets
import subprocess

ROOT = Path(__file__).resolve().parents[1]
DOCKER = "/usr/local/bin/docker"
ENV_FILE = ROOT / ".env.eims"


def run_sql(script, sql):
    return subprocess.run(
        [DOCKER, "exec", "-i", "chs-mariadb", "sh", "-c", script],
        input=sql, text=True, capture_output=True, check=True,
    ).stdout


def main():
    # Refuse to provision if local credentials are not excluded from Git.
    subprocess.run(["git", "check-ignore", "--quiet", ".env.eims"], cwd=ROOT, check=True)
    if not ENV_FILE.exists():
        fd = os.open(ENV_FILE, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as output:
            output.write("EIMS_DB_HOST=127.0.0.1\nEIMS_DB_PORT=3306\n"
                         "EIMS_DB_NAME=eims_poc\nEIMS_DB_USER=eims_app\n"
                         "EIMS_DB_PASSWORD=" + secrets.token_urlsafe(32) + "\n")
    values = dict(line.split("=", 1) for line in ENV_FILE.read_text().splitlines()
                  if "=" in line and not line.startswith("#"))
    password = values["EIMS_DB_PASSWORD"]
    if values["EIMS_DB_NAME"] != "eims_poc" or values["EIMS_DB_USER"] != "eims_app":
        raise ValueError("This bootstrap script provisions eims_poc / eims_app only")
    if not re.fullmatch(r"[A-Za-z0-9_-]{32,128}", password):
        raise ValueError("Use a generated URL-safe password (32-128 characters)")

    root_script = ('MYSQL_PWD="$MARIADB_ROOT_PASSWORD" exec mariadb --no-defaults '
                   '--protocol=SOCKET -uroot --default-character-set=utf8mb4')
    # Password is restricted above; SQL is sent via stdin, never printed or put in argv.
    run_sql(root_script, f"""
        CREATE DATABASE IF NOT EXISTS eims_poc
            CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
        CREATE USER IF NOT EXISTS 'eims_app'@'%' IDENTIFIED BY '{password}';
        GRANT ALL PRIVILEGES ON eims_poc.* TO 'eims_app'@'%';
    """)
    app_script = ('IFS= read -r MYSQL_PWD; export MYSQL_PWD; '
                  'exec mariadb --no-defaults --protocol=TCP -h127.0.0.1 '
                  '-P3306 -ueims_app eims_poc --default-character-set=utf8mb4 --batch')
    result = run_sql(app_script, password + "\nSELECT DATABASE(), CURRENT_USER(), @@character_set_database;\n")
    if "eims_poc" not in result or "utf8mb4" not in result:
        raise RuntimeError("EIMS database verification failed")
    print(result.strip())
    print("EIMS database ready. Password stored only in ignored .env.eims.")


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        # Avoid dumping SQL input/credentials in exception output.
        raise SystemExit(f"Provisioning command failed (exit {error.returncode}); verify container and local credentials")
