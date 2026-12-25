"""
Shared pytest fixtures.

A separate database, sb_volt_test, is built from backend/database/schema.sql and
sample_data.sql before the tests and dropped afterwards, so the real sb_volt
data is never touched. The MySQL login comes from backend/.env.
"""
import sys
from pathlib import Path

import mysql.connector
import pytest
from werkzeug.security import generate_password_hash

BACKEND = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND))

from app import create_app  # noqa: E402
from config import Config  # noqa: E402
from database.setup_db import build_database, connect_server  # noqa: E402

TEST_DB = "sb_volt_test"
TEST_PASSWORD = "pytest-only-password"


@pytest.fixture(scope="session")
def app():
    build_database(Config, TEST_DB)
    _set_test_passwords()
    application = create_app({"TESTING": True, "DB_NAME": TEST_DB, "WTF_CSRF_ENABLED": False})
    yield application
    conn = connect_server(Config)
    try:
        conn.cursor().execute("DROP DATABASE IF EXISTS sb_volt_test")
    finally:
        conn.close()


def _set_test_passwords():
    """Give every account a known test password (the demo passwords stay in the README only)."""
    conn = db_connection()
    try:
        cur = conn.cursor()
        cur.execute("UPDATE user_accounts SET password_hash = %s", (generate_password_hash(TEST_PASSWORD),))
        conn.commit()
    finally:
        conn.close()


def db_connection():
    return mysql.connector.connect(host=Config.DB_HOST, port=Config.DB_PORT, user=Config.DB_USER,
                                   password=Config.DB_PASSWORD, database=TEST_DB, autocommit=True)


@pytest.fixture
def db(app):
    """A direct connection to the test database (autocommit), for SQL-level checks."""
    conn = db_connection()
    yield conn
    conn.close()


def scalar(conn, sql, params=None):
    cur = conn.cursor()
    cur.execute(sql, params)
    row = cur.fetchone()
    cur.fetchall()
    cur.close()
    return row[0] if row else None


@pytest.fixture
def client(app):
    return app.test_client()


def login(client, username, password=TEST_PASSWORD):
    """One login form: the server reads the role from user_accounts."""
    return client.post("/login", data={"username": username, "password": password})


@pytest.fixture
def admin(client):
    response = login(client, "admin")
    assert response.status_code == 302
    return client


@pytest.fixture
def bilal(client):
    """Technician Bilal K. (employee 1)."""
    response = login(client, "bilal")
    assert response.status_code == 302
    return client


@pytest.fixture
def usman(client):
    """Technician Usman T. (employee 2)."""
    response = login(client, "usman")
    assert response.status_code == 302
    return client
