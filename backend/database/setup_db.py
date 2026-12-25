"""
database/setup_db.py - load schema.sql and sample_data.sql without MySQL Workbench.

    python backend/database/setup_db.py            # (re)creates sb_volt with the sample data
    python backend/database/setup_db.py --schema-only

It uses the DB_* settings in backend/.env. The pytest suite uses the same code
to build a separate test database (sb_volt_test).

The .sql files are written for Workbench / the mysql client, which understand
"DELIMITER $$". The Python driver does not, so split_sql() cuts the script into
single statements itself (respecting quotes and comments).
"""
import re
import sys
from pathlib import Path

import mysql.connector

DATABASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(DATABASE_DIR.parent))   # so `import config` works when run directly


def split_sql(script):
    """Yield the statements of a MySQL script, honouring DELIMITER lines."""
    delimiter = ";"
    buf = []
    i, n = 0, len(script)
    at_line_start = True
    while i < n:
        if at_line_start:
            m = re.match(r"[ \t]*DELIMITER[ \t]+(\S+)[ \t]*(\r?\n|$)", script[i:], re.I)
            if m:
                delimiter = m.group(1)
                i += m.end()
                continue
        ch = script[i]
        at_line_start = ch == "\n"

        # comments: -- ..., # ..., /* ... */
        if script.startswith("-- ", i) or script.startswith("--\n", i) or ch == "#":
            end = script.find("\n", i)
            i = n if end == -1 else end
            continue
        if script.startswith("/*", i):
            end = script.find("*/", i + 2)
            i = n if end == -1 else end + 2
            continue

        # quoted text: copy as-is until the closing quote ('' and \' are escapes)
        if ch in ("'", '"', "`"):
            j = i + 1
            while j < n:
                if script[j] == "\\" and ch != "`":
                    j += 2
                    continue
                if script[j] == ch:
                    if j + 1 < n and script[j + 1] == ch:
                        j += 2
                        continue
                    break
                j += 1
            buf.append(script[i:j + 1])
            i = j + 1
            continue

        if script.startswith(delimiter, i):
            statement = "".join(buf).strip()
            if statement:
                yield statement
            buf = []
            i += len(delimiter)
            continue

        buf.append(ch)
        i += 1

    tail = "".join(buf).strip()
    if tail:
        yield tail


def run_sql_file(conn, path, database_name="sb_volt"):
    """Run every statement of a .sql file. database_name replaces 'sb_volt'
    (used by the tests to build sb_volt_test from the same files)."""
    script = Path(path).read_text(encoding="utf-8")
    if database_name != "sb_volt":
        script = re.sub(r"\bsb_volt\b", database_name, script)
    cur = conn.cursor()
    try:
        for statement in split_sql(script):
            cur.execute(statement)
            if cur.with_rows:
                cur.fetchall()
        conn.commit()
    finally:
        cur.close()


def connect_server(cfg):
    """Connect to the MySQL server without choosing a database."""
    return mysql.connector.connect(host=cfg.DB_HOST, port=cfg.DB_PORT, user=cfg.DB_USER,
                                   password=cfg.DB_PASSWORD, charset="utf8mb4")


def build_database(cfg, database_name, with_sample_data=True):
    conn = connect_server(cfg)
    try:
        run_sql_file(conn, DATABASE_DIR / "schema.sql", database_name)
        if with_sample_data:
            run_sql_file(conn, DATABASE_DIR / "sample_data.sql", database_name)
    finally:
        conn.close()


if __name__ == "__main__":
    from config import Config

    only_schema = "--schema-only" in sys.argv
    build_database(Config, Config.DB_NAME, with_sample_data=not only_schema)
    print(f"Database {Config.DB_NAME} created" + ("" if only_schema else " with the sample data") + ".")
