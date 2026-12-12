"""Shared test setup.

The env vars below MUST be set before anything imports `app.*`: settings are read
at import time, and `app.main` runs init_db() on import. Pointing DB_PATH and
UPLOAD_DIR at a temp dir keeps tests away from the real data/app.db.
"""
import os
import tempfile
from io import BytesIO
from pathlib import Path

_TEST_DIR = Path(tempfile.mkdtemp(prefix="spendly-tests-"))
(_TEST_DIR / "uploads").mkdir()

TEST_USER_NAME = "Test User"
TEST_USER_EMAIL = "test@example.com"
TEST_USER_PASSWORD = "test-password-123"

os.environ["DB_PATH"] = str(_TEST_DIR / "app.db")
os.environ["UPLOAD_DIR"] = str(_TEST_DIR / "uploads")
os.environ["DEV_USER_NAME"] = TEST_USER_NAME
os.environ["DEV_USER_EMAIL"] = TEST_USER_EMAIL
os.environ["DEV_USER_PASSWORD"] = TEST_USER_PASSWORD

import openpyxl

import sqlite3
import pytest


@pytest.fixture
def db_conn():
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.execute("""
        CREATE TABLE transactions (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            date            TEXT    NOT NULL,
            beneficiary     TEXT    NOT NULL,
            txn_note        TEXT    NOT NULL DEFAULT '',
            withdraw_amount REAL    NOT NULL,
            deposit_amount  REAL    NOT NULL,
            category        TEXT,
            category_source TEXT,
            upload_id       INTEGER
        )
    """)
    conn.commit()
    yield conn
    conn.close()


# ------------------------------------------------------------------ #
# Route-test helpers                                                  #
# These are the ONLY places that know which web framework is in use,  #
# so test_routes.py stays unchanged across a Flask -> FastAPI move.   #
# ------------------------------------------------------------------ #
@pytest.fixture
def client():
    """Fresh test client with an empty transactions table."""
    from fastapi.testclient import TestClient
    from app.main import app
    from app.db.db import get_db

    # Entering the context runs the lifespan (init_db + dev user registration)
    with TestClient(app, follow_redirects=False) as c:
        conn = get_db()
        conn.execute("DELETE FROM transactions")
        conn.execute("DELETE FROM uploads")
        conn.commit()
        conn.close()
        yield c


def post_file(client, url, field, filename, content: bytes):
    """POST a multipart file upload, following redirects."""
    return client.post(url, files={field: (filename, BytesIO(content))},
                       follow_redirects=True)


@pytest.fixture
def logged_in(client):
    resp = client.post(
        "/login",
        data={"email": TEST_USER_EMAIL, "password": TEST_USER_PASSWORD},
    )
    assert resp.status_code in (302, 303, 307)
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
