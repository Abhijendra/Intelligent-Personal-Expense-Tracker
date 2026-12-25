"""Uploads, manual categories and the database upgrade, tested through the API."""
import os
from io import BytesIO
from pathlib import Path

import openpyxl

from tests.conftest import make_statement_xlsx, post_file


def seed_transactions():
    from app.db.db import insert_transactions

    insert_transactions([
        {"date": "2026-04-01", "beneficiary": "Big Bazaar", "txn_note": "groceries",
         "withdraw_amount": 300.0, "deposit_amount": 0.0, "category": "Groceries"},
        {"date": "2026-04-10", "beneficiary": "Zomato", "txn_note": "dinner",
         "withdraw_amount": 100.0, "deposit_amount": 0.0, "category": "Food"},
        {"date": "2026-05-05", "beneficiary": "Netflix", "txn_note": "nflx-monthly",
         "withdraw_amount": 50.0, "deposit_amount": 0.0, "category": "Entertainment"},
    ])


# ------------------------------------------------------------------ #
# Upload                                                              #
# ------------------------------------------------------------------ #

def count_transactions() -> int:
    from app.db.db import get_db

    conn = get_db()
    n = conn.execute("SELECT COUNT(*) FROM transactions").fetchone()[0]
    conn.close()
    return n


def test_upload_corrupt_xlsx_shows_error(logged_in, no_llm):
    resp = post_file(logged_in, "/api/upload", "statement", "bad.xlsx", b"not a real workbook")
    assert resp.status_code == 400
    assert "Could not read .xlsx file" in resp.text
    assert count_transactions() == 0


def test_upload_xlsx_without_date_header_shows_error(logged_in, no_llm):
    wb = openpyxl.Workbook()
    wb.active.append(["Foo", "Bar"])
    buf = BytesIO()
    wb.save(buf)
    resp = post_file(logged_in, "/api/upload", "statement", "nohdr.xlsx", buf.getvalue())
    assert resp.status_code == 400
    assert "Header row with 'Date' column not found" in resp.json()["detail"]
    assert count_transactions() == 0


def test_upload_valid_xlsx_imports_rows(logged_in, no_llm):
    content = make_statement_xlsx([
        ("2026-04-01", "UPI-ZOMATO@okaxis-dinner", 250.0, None),
        ("2026-04-02", "SALARY CREDIT", None, 5000.0),
        ("2026-04-03", "ZERO ROW", 0, 0),   # skipped by parser
    ])
    resp = post_file(logged_in, "/api/upload", "statement", "april.xlsx", content)
    assert resp.status_code == 200
    assert "2 transactions imported successfully." in resp.text
    assert count_transactions() == 2
    assert len(no_llm) == 1 and len(no_llm[0]) == 2   # categoriser got the new ids
    assert list(Path(os.environ["UPLOAD_DIR"]).glob("*_april.xlsx"))


def _uploads():
    from app.db.db import get_db

    conn = get_db()
    rows = [dict(r) for r in conn.execute("SELECT * FROM uploads ORDER BY id")]
    conn.close()
    return rows


def test_upload_records_history_and_links_transactions(logged_in, no_llm):
    content = make_statement_xlsx([
        ("2026-04-01", "UPI-ZOMATO@okaxis-dinner", 250.0, None),
        ("2026-04-02", "SALARY CREDIT", None, 5000.0),
    ])
    post_file(logged_in, "/api/upload", "statement", "history.xlsx", content)
    [up] = _uploads()
    assert up["filename"] == "history.xlsx"
    assert (up["rows_inserted"], up["rows_skipped"]) == (2, 0)
    assert Path(up["stored_path"]).exists()

    from app.db.db import get_db
    conn = get_db()
    linked = conn.execute("SELECT COUNT(*) FROM transactions WHERE upload_id = ?",
                          (up["id"],)).fetchone()[0]
    conn.close()
    assert linked == 2


def test_same_filename_twice_keeps_both_files(logged_in, no_llm):
    first = make_statement_xlsx([("2026-04-01", "UPI-ZOMATO@okaxis-dinner", 250.0, None)])
    second = make_statement_xlsx([("2026-05-01", "UPI-ZOMATO@okaxis-lunch", 300.0, None)])
    post_file(logged_in, "/api/upload", "statement", "same.xlsx", first)
    post_file(logged_in, "/api/upload", "statement", "same.xlsx", second)
    ups = _uploads()
    assert len(ups) == 2
    assert ups[0]["stored_path"] != ups[1]["stored_path"]
    assert all(Path(u["stored_path"]).exists() for u in ups)


def test_failed_uploads_are_not_recorded(logged_in, no_llm):
    post_file(logged_in, "/api/upload", "statement", "notes.txt", b"hello")
    post_file(logged_in, "/api/upload", "statement", "bad.xlsx", b"not a real workbook")
    assert _uploads() == []
    assert not list(Path(os.environ["UPLOAD_DIR"]).glob("*_bad.xlsx"))


def test_upload_duplicate_rows_are_skipped(logged_in, no_llm):
    content = make_statement_xlsx([("2026-04-01", "UPI-ZOMATO@okaxis-dinner", 250.0, None)])
    post_file(logged_in, "/api/upload", "statement", "a.xlsx", content)
    resp = post_file(logged_in, "/api/upload", "statement", "a.xlsx", content)
    assert "0 transactions imported. 1 duplicates skipped." in resp.text
    assert count_transactions() == 1


# ------------------------------------------------------------------ #
# Manual category change                                              #
# ------------------------------------------------------------------ #
def _txn_row(txn_id):
    from app.db.db import get_db

    conn = get_db()
    row = conn.execute("SELECT category, category_source FROM transactions WHERE id = ?", (txn_id,)).fetchone()
    conn.close()
    return row


def _insert_one(withdraw=100.0, deposit=0.0, category="food", note="x"):
    from app.db.db import insert_transactions

    return insert_transactions([{
        "date": "2026-04-01", "beneficiary": "B", "txn_note": note,
        "withdraw_amount": withdraw, "deposit_amount": deposit, "category": category,
    }])["ids"][0]


def test_set_category_marks_manual(logged_in):
    txn_id = _insert_one()
    resp = logged_in.post(f"/api/transactions/{txn_id}/category", json={"category": "travel"})
    assert resp.status_code == 200
    assert resp.json()["is_manual"] is True
    row = _txn_row(txn_id)
    assert (row["category"], row["category_source"]) == ("travel", "manual")


def test_set_category_accepts_miscellaneous(logged_in):
    txn_id = _insert_one()
    assert logged_in.post(f"/api/transactions/{txn_id}/category",
                          json={"category": "Miscellaneous"}).status_code == 200


def test_set_category_rejects_unknown_category(logged_in):
    txn_id = _insert_one()
    resp = logged_in.post(f"/api/transactions/{txn_id}/category", json={"category": "nonsense"})
    assert resp.status_code == 400
    assert _txn_row(txn_id)["category"] == "food"


def test_set_category_unknown_transaction_404(logged_in):
    assert logged_in.post("/api/transactions/99999/category", json={"category": "food"}).status_code == 404


def test_set_category_rejects_deposit(logged_in):
    txn_id = _insert_one(withdraw=0.0, deposit=50.0, category=None, note="refund")
    assert logged_in.post(f"/api/transactions/{txn_id}/category", json={"category": "food"}).status_code == 400


def test_auto_keeps_category_and_clears_manual_flag(logged_in):
    txn_id = _insert_one()
    logged_in.post(f"/api/transactions/{txn_id}/category", json={"category": "travel"})
    resp = logged_in.post(f"/api/transactions/{txn_id}/category", json={"category": "__auto__"})
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok", "category": "travel", "is_manual": False}
    row = _txn_row(txn_id)
    assert (row["category"], row["category_source"]) == ("travel", "keyword")


def test_refresh_preserves_manual_category(logged_in):
    txn_id = _insert_one(note="zomato dinner", category="shopping")
    logged_in.post(f"/api/transactions/{txn_id}/category", json={"category": "travel"})
    logged_in.post("/api/refresh-categories")
    assert _txn_row(txn_id)["category"] == "travel"


def test_init_db_migrates_old_schema(tmp_path, monkeypatch):
    """A DB created before upload history gains upload_id + uploads, keeping its rows."""
    import sqlite3
    import app.db.db as dbmod

    old = tmp_path / "old.db"
    conn = sqlite3.connect(old)
    conn.execute("""
        CREATE TABLE transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT, date TEXT NOT NULL,
            beneficiary TEXT NOT NULL, txn_note TEXT NOT NULL DEFAULT '',
            withdraw_amount REAL NOT NULL, deposit_amount REAL NOT NULL,
            category TEXT, category_source TEXT,
            UNIQUE(date, beneficiary, txn_note, withdraw_amount, deposit_amount))
    """)
    conn.execute("INSERT INTO transactions (date, beneficiary, withdraw_amount, deposit_amount)"
                 " VALUES ('2026-01-01', 'x', 10, 0)")
    conn.commit()
    conn.close()

    monkeypatch.setattr(dbmod, "DB_PATH", old)
    dbmod.init_db()

    conn = sqlite3.connect(old)
    cols = [r[1] for r in conn.execute("PRAGMA table_info(transactions)")]
    assert "upload_id" in cols
    assert conn.execute("SELECT upload_id FROM transactions").fetchone() == (None,)
    assert conn.execute("SELECT COUNT(*) FROM uploads").fetchone() == (0,)
    conn.close()
