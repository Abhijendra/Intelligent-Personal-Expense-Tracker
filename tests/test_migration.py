"""The one-off copy from SQLite to PostgreSQL."""
import sqlite3

import pytest

from app.db.db import (create_upload, get_db, get_transaction, get_user_by_email,
                       insert_transactions, list_uploads)
from scripts.migrate_sqlite_to_postgres import migrate
from tests.conftest import owner_id


@pytest.fixture
def old_db(tmp_path):
    path = tmp_path / "app.db"
    conn = sqlite3.connect(path)
    conn.executescript("""
        CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT, email TEXT, password_hash TEXT, created_at TEXT);
        CREATE TABLE uploads (id INTEGER PRIMARY KEY, filename TEXT, stored_path TEXT, uploaded_at TEXT,
                              rows_inserted INTEGER, rows_skipped INTEGER);
        CREATE TABLE transactions (id INTEGER PRIMARY KEY, date TEXT, beneficiary TEXT, txn_note TEXT,
                                   withdraw_amount REAL, deposit_amount REAL, category TEXT,
                                   category_source TEXT, upload_id INTEGER);
        INSERT INTO users VALUES (4, 'Old User', 'old@example.com', 'hash', '2026-01-01 10:00:00');
        INSERT INTO uploads VALUES (7, 'jan.xls', '/x/7_jan.xls', '2026-01-02 10:00:00', 2, 0);
        INSERT INTO transactions VALUES (20, '2026-01-01', 'A', '', 1234567.89, 0, 'food', 'manual', 7);
        INSERT INTO transactions VALUES (30, '2026-01-02', 'B', 'n', 0, 0.1, NULL, NULL, NULL);
    """)
    conn.close()
    return path


def test_migrate_copies_everything(db, old_db):
    assert migrate(old_db) == {"users": 1, "uploads": 1, "transactions": 2}

    txn = get_transaction(owner_id(), 20)
    assert (str(txn["withdraw_amount"]), txn["category"], txn["category_source"]) == (
        "1234567.89", "food", "manual")
    assert get_user_by_email("old@example.com")["password_hash"] == "hash"
    [upload] = list_uploads(owner_id())
    assert (upload["id"], upload["uploaded_at"]) == (7, "2026-01-02 10:00:00")

    # New rows continue after the copied ids
    assert create_upload(owner_id(), "feb.xls") == 8
    new = insert_transactions(owner_id(), [{"date": "2026-02-01", "beneficiary": "C", "txn_note": "",
                                            "withdraw_amount": 1, "deposit_amount": 0, "category": None}])
    assert new["ids"] == [31]


def test_migrate_refuses_to_run_twice(db, old_db):
    migrate(old_db)
    with pytest.raises(SystemExit, match="already has rows"):
        migrate(old_db)
    with get_db() as conn:
        assert conn.execute("SELECT COUNT(*) AS n FROM transactions").fetchone()["n"] == 2
