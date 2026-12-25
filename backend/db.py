"""
db.py - the MySQL connection and four small helpers used by every route.

* One connection per request: opened on first use, stored in flask.g and closed
  when the request ends (anything not committed is rolled back).
* Every query is PARAMETERIZED: values are passed separately as `params` and the
  driver sends them safely. SQL is never built with f-strings, % or .format().

    rows = query("SELECT * FROM customers WHERE phone = %s", (phone,))
    row  = query("SELECT * FROM customers WHERE customer_id = %s", (cid,), one=True)
    new_id = execute("INSERT INTO customers (customer_name, phone) VALUES (%s, %s)", (name, phone))
    call_proc("generate_invoice", (booking_id, due_date, discount))
"""
import warnings
from contextlib import contextmanager

import mysql.connector
from flask import current_app, g

# MySQL error numbers the app reacts to
ER_DUP_ENTRY = 1062          # UNIQUE value already used
ER_NO_REFERENCED_ROW = 1452  # foreign key points to a missing row
ER_CHECK_VIOLATED = 3819     # CHECK constraint failed
ER_SIGNAL = 1644             # SIGNAL SQLSTATE '45000' from our procedures / triggers


def get_db():
    """The request's connection (opened on first use)."""
    if "db" not in g:
        cfg = current_app.config
        g.db = mysql.connector.connect(
            host=cfg["DB_HOST"],
            port=cfg["DB_PORT"],
            user=cfg["DB_USER"],
            password=cfg["DB_PASSWORD"],
            database=cfg["DB_NAME"],
            charset="utf8mb4",
            collation="utf8mb4_0900_ai_ci",
            autocommit=False,
            connection_timeout=5,
        )
    return g.db


def close_db(_exc=None):
    """Called by Flask at the end of every request."""
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def query(sql, params=None, one=False):
    """Run a SELECT. Returns a list of dicts, or one dict / None with one=True."""
    cur = get_db().cursor(dictionary=True)
    try:
        cur.execute(sql, params)
        rows = cur.fetchall()
    finally:
        cur.close()
    if one:
        return rows[0] if rows else None
    return rows


def execute(sql, params=None):
    """Run one INSERT / UPDATE / DELETE and COMMIT it. Returns the new AUTO_INCREMENT id."""
    conn = get_db()
    cur = conn.cursor()
    try:
        cur.execute(sql, params)
        conn.commit()
        return cur.lastrowid
    except mysql.connector.Error:
        conn.rollback()
        raise
    finally:
        cur.close()


@contextmanager
def transaction():
    """Several statements that must succeed or fail together:

        with transaction() as cur:
            cur.execute("INSERT ...", (...))
            cur.execute("INSERT ...", (...))
    """
    conn = get_db()
    cur = conn.cursor()
    try:
        yield cur
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()


def call_proc(name, args):
    """CALL a stored procedure and COMMIT. Its result sets (if any) are discarded."""
    conn = get_db()
    cur = conn.cursor()
    try:
        cur.callproc(name, args)
        for result in stored_results(cur):
            result.fetchall()
        conn.commit()
    except mysql.connector.Error:
        conn.rollback()
        raise
    finally:
        cur.close()


def stored_results(cur):
    """The result sets of callproc(). Newer mysql-connector versions are turning
    cursor.stored_results() from a method into a property; this works with both."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)
        results = cur.stored_results
        return list(results() if callable(results) else results)


def rule_message(err):
    """The message of a business rule raised with SIGNAL (error 1644), else None."""
    return err.msg if getattr(err, "errno", None) == ER_SIGNAL else None
