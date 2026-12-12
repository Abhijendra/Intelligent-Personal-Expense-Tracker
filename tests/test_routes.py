"""Route-level smoke tests.

Written against Flask first so they can act as a safety net for the FastAPI
migration. They deliberately avoid framework specifics (redirect status code,
absolute vs relative Location, response object API beyond status/text/json).
"""
import os
from io import BytesIO
from pathlib import Path
from urllib.parse import urlparse

import openpyxl
import pytest

from tests.conftest import (
    TEST_USER_EMAIL,
    TEST_USER_NAME,
    TEST_USER_PASSWORD,
    make_statement_xlsx,
    post_file,
)

REDIRECT_CODES = (302, 303, 307)


def location_path(resp) -> str:
    return urlparse(resp.headers["Location"]).path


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
# Public pages                                                        #
# ------------------------------------------------------------------ #
@pytest.mark.parametrize("path", ["/", "/login", "/terms", "/privacy"])
def test_public_pages_render(client, path):
    resp = client.get(path)
    assert resp.status_code == 200
    assert "<html" in resp.text.lower()


def test_static_css_served(client):
    assert client.get("/static/css/style.css").status_code == 200


def test_unknown_route_404(client):
    assert client.get("/no-such-page").status_code == 404


# ------------------------------------------------------------------ #
# Auth                                                                #
# ------------------------------------------------------------------ #
@pytest.mark.parametrize("method,path", [
    ("get", "/profile"),
    ("post", "/upload"),
    ("post", "/refresh-categories"),
    ("get", "/category/add"),
])
def test_protected_routes_redirect_to_login(client, method, path):
    resp = getattr(client, method)(path)
    assert resp.status_code in REDIRECT_CODES
    assert location_path(resp) == "/login"


def test_login_wrong_password_shows_error(client):
    resp = client.post("/login", data={"email": TEST_USER_EMAIL, "password": "nope"})
    assert resp.status_code == 200
    assert "Invalid email or password." in resp.text


def test_login_unknown_email_shows_error(client):
    resp = client.post("/login", data={"email": "ghost@example.com", "password": "x"})
    assert resp.status_code == 200
    assert "Invalid email or password." in resp.text


def test_login_success_redirects_to_profile(client):
    resp = client.post(
        "/login", data={"email": TEST_USER_EMAIL, "password": TEST_USER_PASSWORD}
    )
    assert resp.status_code in REDIRECT_CODES
    assert location_path(resp) == "/profile"
    assert client.get("/profile").status_code == 200


def test_login_page_redirects_when_already_logged_in(logged_in):
    resp = logged_in.get("/login")
    assert resp.status_code in REDIRECT_CODES
    assert location_path(resp) == "/profile"


def test_navbar_reflects_session(client):
    assert "Sign out" not in client.get("/").text
    client.post("/login", data={"email": TEST_USER_EMAIL, "password": TEST_USER_PASSWORD})
    page = client.get("/").text
    assert "Sign out" in page
    assert TEST_USER_NAME.split()[0] in page


def test_logout_clears_session(logged_in):
    resp = logged_in.get("/logout")
    assert resp.status_code in REDIRECT_CODES
    assert location_path(resp) == "/"
    after = logged_in.get("/profile")
    assert after.status_code in REDIRECT_CODES
    assert location_path(after) == "/login"


# ------------------------------------------------------------------ #
# Profile                                                             #
# ------------------------------------------------------------------ #
def test_profile_empty_state(logged_in):
    resp = logged_in.get("/profile")
    assert resp.status_code == 200
    assert TEST_USER_NAME.split()[0] in resp.text  # shown in the navbar
    assert "₹0.00" in resp.text
    assert "N/A" in resp.text


def test_profile_shows_stats_and_categories(logged_in):
    seed_transactions()
    text = logged_in.get("/profile").text
    assert "₹450.00" in text          # 300 + 100 + 50
    assert "Groceries" in text        # top category by spend
    assert "Food" in text
    assert "Entertainment" in text
    assert "groceries" in text


def test_profile_date_filter(logged_in):
    seed_transactions()
    text = logged_in.get("/profile?start_date=2026-04-05&end_date=2026-04-30").text
    assert "₹100.00" in text
    assert "dinner" in text
    assert "groceries" not in text    # 04-01, before range
    assert "nflx-monthly" not in text  # 05-05, after range


def test_profile_ignores_blank_filter_params(logged_in):
    seed_transactions()
    text = logged_in.get("/profile?start_date=&end_date=").text
    assert "₹450.00" in text


# ------------------------------------------------------------------ #
# Upload                                                              #
# ------------------------------------------------------------------ #
@pytest.fixture
def no_llm(monkeypatch):
    """Upload calls categorise_transactions, which may hit OpenAI. Stub it."""
    import app.api.transactions as main

    calls = []
    monkeypatch.setattr(main, "categorise_transactions", lambda ids: calls.append(list(ids)))
    return calls


def count_transactions() -> int:
    from app.db.db import get_db

    conn = get_db()
    n = conn.execute("SELECT COUNT(*) FROM transactions").fetchone()[0]
    conn.close()
    return n


def test_upload_rejects_wrong_extension(logged_in, no_llm):
    resp = post_file(logged_in, "/upload", "statement", "notes.txt", b"hello")
    assert resp.status_code == 200
    assert "Please upload a valid Excel file" in resp.text
    assert count_transactions() == 0
    assert no_llm == []


def test_upload_without_file_is_rejected(logged_in, no_llm):
    resp = logged_in.post("/upload", data={}, follow_redirects=True)
    assert resp.status_code == 200
    assert "Please upload a valid Excel file" in resp.text


def test_upload_corrupt_xlsx_shows_error(logged_in, no_llm):
    resp = post_file(logged_in, "/upload", "statement", "bad.xlsx", b"not a real workbook")
    assert resp.status_code == 200
    assert "Could not read .xlsx file" in resp.text
    assert count_transactions() == 0


def test_upload_xlsx_without_date_header_shows_error(logged_in, no_llm):
    wb = openpyxl.Workbook()
    wb.active.append(["Foo", "Bar"])
    buf = BytesIO()
    wb.save(buf)
    resp = post_file(logged_in, "/upload", "statement", "nohdr.xlsx", buf.getvalue())
    assert "Header row with &#39;Date&#39; column not found" in resp.text or \
           "Header row with 'Date' column not found" in resp.text
    assert count_transactions() == 0


def test_upload_valid_xlsx_imports_rows(logged_in, no_llm):
    content = make_statement_xlsx([
        ("2026-04-01", "UPI-ZOMATO@okaxis-dinner", 250.0, None),
        ("2026-04-02", "SALARY CREDIT", None, 5000.0),
        ("2026-04-03", "ZERO ROW", 0, 0),   # skipped by parser
    ])
    resp = post_file(logged_in, "/upload", "statement", "april.xlsx", content)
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
    resp = post_file(logged_in, "/upload", "statement", "history.xlsx", content)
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
    assert "Uploaded Statements" in resp.text and "history.xlsx" in resp.text


def test_same_filename_twice_keeps_both_files(logged_in, no_llm):
    first = make_statement_xlsx([("2026-04-01", "UPI-ZOMATO@okaxis-dinner", 250.0, None)])
    second = make_statement_xlsx([("2026-05-01", "UPI-ZOMATO@okaxis-lunch", 300.0, None)])
    post_file(logged_in, "/upload", "statement", "same.xlsx", first)
    post_file(logged_in, "/upload", "statement", "same.xlsx", second)
    ups = _uploads()
    assert len(ups) == 2
    assert ups[0]["stored_path"] != ups[1]["stored_path"]
    assert all(Path(u["stored_path"]).exists() for u in ups)


def test_failed_uploads_are_not_recorded(logged_in, no_llm):
    post_file(logged_in, "/upload", "statement", "notes.txt", b"hello")
    post_file(logged_in, "/upload", "statement", "bad.xlsx", b"not a real workbook")
    assert _uploads() == []
    assert not list(Path(os.environ["UPLOAD_DIR"]).glob("*_bad.xlsx"))


def test_profile_upload_history_empty_state(logged_in):
    assert "No statements uploaded yet." in logged_in.get("/profile").text


def test_upload_duplicate_rows_are_skipped(logged_in, no_llm):
    content = make_statement_xlsx([("2026-04-01", "UPI-ZOMATO@okaxis-dinner", 250.0, None)])
    post_file(logged_in, "/upload", "statement", "a.xlsx", content)
    resp = post_file(logged_in, "/upload", "statement", "a.xlsx", content)
    assert "0 transactions imported. 1 duplicates skipped." in resp.text
    assert count_transactions() == 1


def test_flash_message_shown_only_once(logged_in, no_llm):
    post_file(logged_in, "/upload", "statement", "x.txt", b"hi")
    assert "Please upload a valid Excel file" not in logged_in.get("/profile").text


# ------------------------------------------------------------------ #
# Other POST / placeholder routes                                     #
# ------------------------------------------------------------------ #
def test_refresh_categories_returns_json(logged_in, monkeypatch):
    import app.api.transactions as main

    monkeypatch.setattr(main, "recategorise_all_transactions", lambda: 7)
    resp = logged_in.post("/refresh-categories")
    assert resp.status_code == 200
    # Flask exposes .json (property); Starlette's TestClient uses .json() (method).
    body = resp.json() if callable(resp.json) else resp.json
    assert body == {"status": "ok", "updated": 7}


def test_refresh_categories_rejects_get(logged_in):
    assert logged_in.get("/refresh-categories").status_code == 405


def test_category_add_placeholder(logged_in):
    resp = logged_in.get("/category/add")
    assert resp.status_code == 200
    assert resp.text == "Add item"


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


def test_set_category_requires_login(client):
    resp = client.post("/transactions/1/category", json={"category": "food"})
    assert resp.status_code in REDIRECT_CODES
    assert location_path(resp) == "/login"


def test_set_category_marks_manual(logged_in):
    txn_id = _insert_one()
    resp = logged_in.post(f"/transactions/{txn_id}/category", json={"category": "travel"})
    assert resp.status_code == 200
    assert resp.json()["is_manual"] is True
    row = _txn_row(txn_id)
    assert (row["category"], row["category_source"]) == ("travel", "manual")


def test_set_category_accepts_miscellaneous(logged_in):
    txn_id = _insert_one()
    assert logged_in.post(f"/transactions/{txn_id}/category",
                          json={"category": "Miscellaneous"}).status_code == 200


def test_set_category_rejects_unknown_category(logged_in):
    txn_id = _insert_one()
    resp = logged_in.post(f"/transactions/{txn_id}/category", json={"category": "nonsense"})
    assert resp.status_code == 400
    assert _txn_row(txn_id)["category"] == "food"


def test_set_category_unknown_transaction_404(logged_in):
    assert logged_in.post("/transactions/99999/category", json={"category": "food"}).status_code == 404


def test_set_category_rejects_deposit(logged_in):
    txn_id = _insert_one(withdraw=0.0, deposit=50.0, category=None, note="refund")
    assert logged_in.post(f"/transactions/{txn_id}/category", json={"category": "food"}).status_code == 400


def test_auto_keeps_category_and_clears_manual_flag(logged_in):
    txn_id = _insert_one()
    logged_in.post(f"/transactions/{txn_id}/category", json={"category": "travel"})
    resp = logged_in.post(f"/transactions/{txn_id}/category", json={"category": "__auto__"})
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok", "category": "travel", "is_manual": False}
    row = _txn_row(txn_id)
    assert (row["category"], row["category_source"]) == ("travel", "keyword")


def test_refresh_preserves_manual_category(logged_in):
    txn_id = _insert_one(note="zomato dinner", category="shopping")
    logged_in.post(f"/transactions/{txn_id}/category", json={"category": "travel"})
    logged_in.post("/refresh-categories")
    assert _txn_row(txn_id)["category"] == "travel"


def test_profile_renders_dropdown_for_withdrawals_only(logged_in):
    _insert_one(note="spend")
    _insert_one(withdraw=0.0, deposit=50.0, category=None, note="refund")
    html = logged_in.get("/profile").text
    assert html.count('class="category-select') == 1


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


def test_profile_embeds_chart_data(logged_in):
    import json
    import re

    seed_transactions()
    html = logged_in.get("/profile").text
    match = re.search(r'<script type="application/json" id="chart-data">(.*?)</script>', html, re.S)
    assert match, "chart-data script missing"
    data = json.loads(match.group(1))
    assert all(isinstance(c["value"], float) for c in data["categories"])
    months = {m["month"]: m["value"] for m in data["monthly"]}
    assert months == {"2026-04": 400.0, "2026-05": 50.0}
