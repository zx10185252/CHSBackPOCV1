"""Copy existing local POC records to MariaDB without overwriting either source or target.

Run once after the application has initialized the MariaDB schema:
python3 scripts/migrate-sqlite-to-mariadb.py chsback-poc.sqlite3
Identical IDs/rows are skipped. Conflicting rows abort before any inserts.
"""
import json
from pathlib import Path
import sqlite3
import subprocess
import sys

TABLES = {
    "channel_request": ["id", "subject", "status", "created_at"],
    "terms_document": ["terms_no", "version", "title", "content", "content_type", "is_current"],
    "terms_consent": ["id", "customer_id", "terms_no", "version", "agreed", "recorded_at"],
}


def query(sql):
    script = ('MYSQL_PWD="$MARIADB_PASSWORD" exec mariadb --no-defaults --protocol=TCP '
              '-h127.0.0.1 -u "$MARIADB_USER" "$MARIADB_DATABASE" '
              '--default-character-set=utf8mb4 --batch --raw --skip-column-names')
    result = subprocess.run(["/usr/local/bin/docker", "exec", "-i", "chs-mariadb", "sh", "-c", script],
                            input=sql, text=True, capture_output=True)
    if result.returncode:
        raise RuntimeError("MariaDB migration query failed; no source files changed")
    return result.stdout


def literal(value):
    if value is None:
        return "NULL"
    if isinstance(value, int):
        return str(value)
    return "CONVERT(0x" + str(value).encode("utf-8").hex() + " USING utf8mb4)"


def main():
    source = Path(sys.argv[1]).resolve(strict=True)
    statements, counts = [], {}
    with sqlite3.connect(source.as_uri() + "?mode=ro", uri=True) as db:
        available = {x[0] for x in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        for table, columns in TABLES.items():
            if table not in available:
                continue
            rows = db.execute(f"SELECT {','.join(columns)} FROM {table}").fetchall()
            keys = ["terms_no", "version"] if table == "terms_document" else ["id"]
            args = ",".join("'" + c + "'," + c for c in columns)
            target = [json.loads(line) for line in query(f"SELECT JSON_OBJECT({args}) FROM {table};").splitlines()]
            lookup = {tuple(r[k] for k in keys): r for r in target}
            count = 0
            for values in rows:
                row = dict(zip(columns, values))
                prior = lookup.get(tuple(row[k] for k in keys))
                if prior is not None:
                    if prior != row:
                        raise RuntimeError(f"Conflicting {table} record; migration aborted before writing")
                    continue
                statements.append(f"INSERT INTO {table} ({','.join(columns)}) VALUES ({','.join(map(literal, values))});")
                count += 1
            counts[table] = count
    if statements:
        query("START TRANSACTION;\n" + "\n".join(statements) + "\nCOMMIT;")
    print("Migration complete; newly copied row counts:", counts)


if __name__ == "__main__":
    main()
