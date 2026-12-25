"""Uploads, manual categories tested through the API."""
from io import BytesIO

import openpyxl
import pytest

from app.services.excel_parser import parse_file, parse_upi_ref
from tests.conftest import make_statement_xlsx, owner_id, post_file


def seed_transactions():
    from app.db.db import insert_transactions

    insert_transactions(owner_id(), [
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

    with get_db() as conn:
        return conn.execute("SELECT COUNT(*) AS n FROM transactions").fetchone()["n"]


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


def _uploads():
    from app.db.db import get_db

    with get_db() as conn:
        return conn.execute("SELECT * FROM uploads ORDER BY id").fetchall()


def test_upload_records_history_and_links_transactions(logged_in, no_llm):
    content = make_statement_xlsx([
        ("2026-04-01", "UPI-ZOMATO@okaxis-dinner", 250.0, None),
        ("2026-04-02", "SALARY CREDIT", None, 5000.0),
    ])
    post_file(logged_in, "/api/upload", "statement", "history.xlsx", content)
    [up] = _uploads()
    assert up["filename"] == "history.xlsx"
    assert (up["rows_inserted"], up["rows_skipped"]) == (2, 0)
    assert up["stored_path"] is None   # the file itself is not kept

    from app.db.db import get_db
    with get_db() as conn:
        linked = conn.execute("SELECT COUNT(*) AS n FROM transactions WHERE upload_id = %s",
                              (up["id"],)).fetchone()["n"]
    assert linked == 2


@pytest.mark.parametrize("content,status", [
    (make_statement_xlsx([("2026-04-01", "UPI-ZOMATO@okaxis-dinner", 250.0, None)]), 200),
    (b"not a real workbook", 400),
])
def test_uploaded_file_is_deleted(logged_in, no_llm, tmp_path, monkeypatch, content, status):
    import app.api.transactions as transactions

    monkeypatch.setattr("tempfile.tempdir", str(tmp_path))
    seen = []

    def spy(path):
        seen.append(path)
        assert path.is_file() and path.is_relative_to(tmp_path)
        return parse_file(path)

    monkeypatch.setattr(transactions, "parse_file", spy)
    resp = post_file(logged_in, "/api/upload", "statement", "april.xlsx", content)
    assert resp.status_code == status
    assert len(seen) == 1
    assert list(tmp_path.iterdir()) == []


def test_failed_uploads_are_not_recorded(logged_in, no_llm):
    post_file(logged_in, "/api/upload", "statement", "notes.txt", b"hello")
    post_file(logged_in, "/api/upload", "statement", "bad.xlsx", b"not a real workbook")
    assert _uploads() == []


def test_upload_duplicate_rows_are_skipped(logged_in, no_llm):
    content = make_statement_xlsx([("2026-04-01", "UPI-ZOMATO@okaxis-dinner", 250.0, None)])
    post_file(logged_in, "/api/upload", "statement", "a.xlsx", content)
    resp = post_file(logged_in, "/api/upload", "statement", "a.xlsx", content)
    assert "0 transactions imported. 1 duplicates skipped." in resp.text
    assert count_transactions() == 1


def _tea(ref):
    return ("2026-04-01", f"UPI-TEA SHOP@ybl-YESB0YBLUPI-{ref}-UPI", 20.0, None)


def _saved_teas():
    from app.db.db import get_db

    with get_db() as conn:
        rows = conn.execute("SELECT occurrence, upi_ref FROM transactions ORDER BY id").fetchall()
    return [(r["occurrence"], r["upi_ref"]) for r in rows]


def test_identical_payments_in_one_statement_are_all_saved(logged_in, no_llm):
    content = make_statement_xlsx([_tea("111111111111"), _tea("222222222222")])
    expected = [(1, "111111111111"), (2, "222222222222")]

    first = post_file(logged_in, "/api/upload", "statement", "a.xlsx", content)
    assert (first.json()["inserted"], first.json()["skipped"]) == (2, 0)
    assert _saved_teas() == expected

    again = post_file(logged_in, "/api/upload", "statement", "a.xlsx", content)
    assert (again.json()["inserted"], again.json()["skipped"]) == (0, 2)
    assert _saved_teas() == expected


def test_overlapping_statement_adds_only_new_payments(logged_in, no_llm):
    post_file(logged_in, "/api/upload", "statement", "a.xlsx",
              make_statement_xlsx([_tea("111111111111")]))
    longer = post_file(logged_in, "/api/upload", "statement", "b.xlsx",
                       make_statement_xlsx([_tea("111111111111"), _tea("222222222222")]))
    assert (longer.json()["inserted"], longer.json()["skipped"]) == (1, 1)
    assert _saved_teas() == [(1, "111111111111"), (2, "222222222222")]


@pytest.mark.parametrize("narration,ref", [
    ("UPI-TEA SHOP-TEA@YBL-YESB0YBLUPI-512345678901-PAYMENT FROM PHONE", "512345678901"),
    ("UPI-RAVI-919876543210-1@YBL-YESB0YBLUPI-512345678901-UPI", "512345678901"),  # phone in UPI id
    ("UPI-TEA SHOP@YBL-NO REFERENCE", None),
    ("UPI-TEA SHOP@YBL-YESB0YBLUPI-5123456789012-UPI", None),  # 13 digits
    ("NEFT-HDFC-512345678901-SALARY", None),
    (None, None),
])
def test_parse_upi_ref(narration, ref):
    assert parse_upi_ref(narration) == ref


def test_init_db_upgrades_old_transactions_table(db):
    """A table without occurrence/upi_ref gains them and keeps its rows."""
    from app.db.db import get_db, init_db, insert_transactions

    with get_db() as conn:
        conn.execute("DROP TABLE transactions")
        conn.execute("""
            CREATE TABLE transactions (
                id INTEGER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
                date TEXT COLLATE "C" NOT NULL, beneficiary TEXT NOT NULL,
                txn_note TEXT NOT NULL DEFAULT '', withdraw_amount NUMERIC(14, 2) NOT NULL,
                deposit_amount NUMERIC(14, 2) NOT NULL, category TEXT, category_source TEXT,
                upload_id INTEGER REFERENCES uploads(id),
                UNIQUE (date, beneficiary, txn_note, withdraw_amount, deposit_amount))
        """)
    payment = {"date": "2026-04-01", "beneficiary": "B", "txn_note": "x",
               "withdraw_amount": 20.0, "deposit_amount": 0.0, "category": "food"}
    with get_db() as conn:
        conn.execute("INSERT INTO transactions (date, beneficiary, txn_note, withdraw_amount, "
                     "deposit_amount, category) VALUES ('2026-04-01', 'B', 'x', 20, 0, 'food')")

    init_db()
    init_db()  # safe to repeat

    result = insert_transactions(owner_id(), [{**payment, "occurrence": 1}, {**payment, "occurrence": 2}])
    assert (result["inserted"], result["skipped"]) == (1, 1)
    with get_db() as conn:
        old = conn.execute("SELECT category, occurrence, upi_ref FROM transactions ORDER BY id").fetchone()
    assert old == {"category": "food", "occurrence": 1, "upi_ref": None}


# ------------------------------------------------------------------ #
# Manual category change                                              #
# ------------------------------------------------------------------ #
def _txn_row(txn_id):
    from app.db.db import get_db

    with get_db() as conn:
        return conn.execute("SELECT category, category_source FROM transactions WHERE id = %s",
                            (txn_id,)).fetchone()


def _insert_one(withdraw=100.0, deposit=0.0, category="food", note="x"):
    from app.db.db import insert_transactions

    return insert_transactions(owner_id(), [{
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
