"""Shared test setup.

Settings are read when `app.*` is first imported, so the env vars below MUST be
set before that. Tests run in a temporary PostgreSQL schema (a private set of
tables) that is dropped afterwards. The connection can see only that schema, so
tests never touch the real tables. Set TEST_DATABASE_URL to use another database.
"""
import os
import uuid
from io import BytesIO
from pathlib import Path

import openpyxl
import psycopg
import pytest
from dotenv import load_dotenv
from psycopg import sql
from psycopg.conninfo import make_conninfo

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

TEST_USER_NAME = "Test User"
TEST_USER_EMAIL = "test@example.com"
TEST_USER_PASSWORD = "test-password-123"

_BASE_URL = os.environ.get("TEST_DATABASE_URL") or os.environ["DATABASE_URL"]
_SCHEMA = f"spendly_test_{uuid.uuid4().hex}"
os.environ["DATABASE_URL"] = make_conninfo(_BASE_URL, options=f"-c search_path={_SCHEMA}")
os.environ["DEV_USER_NAME"] = TEST_USER_NAME
os.environ["DEV_USER_EMAIL"] = TEST_USER_EMAIL
os.environ["DEV_USER_PASSWORD"] = TEST_USER_PASSWORD


@pytest.fixture(scope="session", autouse=True)
def test_schema():
    """Create the temporary schema, and drop it when the tests finish."""
    schema = sql.Identifier(_SCHEMA)
    with psycopg.connect(_BASE_URL) as conn:
        conn.execute(sql.SQL("CREATE SCHEMA {}").format(schema))
    yield
    from app.db.db import close_pool

    close_pool()
    with psycopg.connect(_BASE_URL) as conn:
        conn.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(schema))


def _empty_tables():
    """No transactions or uploads, and every user back to the category template."""
    from app.db.db import add_missing_categories, get_db

    with get_db() as conn:
        conn.execute("DELETE FROM transactions")
        conn.execute("DELETE FROM uploads")
        conn.execute("DELETE FROM categories")
        add_missing_categories(conn)


def make_user(email) -> int:
    """The id of the user with this email, created if missing."""
    from app.db.db import get_user_by_email
    from app.services.users import register

    if get_user_by_email(email) is None:
        register(TEST_USER_NAME, email, TEST_USER_PASSWORD)
    return get_user_by_email(email)["id"]


def owner_id() -> int:
    """The signed-in test user, who is also the DEV_USER_EMAIL account."""
    return make_user(TEST_USER_EMAIL)


@pytest.fixture
def db():
    """Empty tables, for tests that don't go through the API."""
    from app.db.db import init_db

    init_db()
    make_user(TEST_USER_EMAIL)
    _empty_tables()


# Route-test helpers
@pytest.fixture
def client():
    """Fresh test client with an empty transactions table."""
    from fastapi.testclient import TestClient
    from app.main import app

    # Entering the context runs the lifespan (init_db + dev user registration)
    with TestClient(app) as c:
        _empty_tables()
        yield c


def post_file(client, url, field, filename, content: bytes):
    """POST a multipart file upload."""
    return client.post(url, files={field: (filename, BytesIO(content))})


@pytest.fixture
def no_llm(monkeypatch):
    """Upload calls categorise_transactions, which may hit OpenAI. Stub it."""
    import app.api.transactions as transactions

    calls = []
    monkeypatch.setattr(transactions, "categorise_transactions", lambda user_id, ids: calls.append(list(ids)))
    return calls


@pytest.fixture
def logged_in(client):
    resp = client.post(
        "/api/login",
        json={"email": TEST_USER_EMAIL, "password": TEST_USER_PASSWORD},
    )
    assert resp.status_code == 200
    return client


def make_statement_xlsx(rows) -> bytes:
    """Build a minimal bank-statement .xlsx. rows: (date, narration, withdrawal, deposit)."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["Statement of account"])
    ws.append(["Date", "Narration", "Withdrawal Amt.", "Deposit Amt."])
    for r in rows:
        ws.append(list(r))
    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()
