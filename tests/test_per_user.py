"""Each user sees and changes only their own transactions and uploads."""
import pytest

from app.core.config import settings
from app.db.db import get_db, init_db, insert_transactions, list_uploads
from app.services.categoriser import categorise_transactions
from scripts.backfill_uploads import backfill
from tests.conftest import (TEST_USER_EMAIL, TEST_USER_PASSWORD, make_statement_xlsx, make_user,
                            owner_id, post_file)

OTHER_EMAIL = "other@example.com"
NETFLIX = ("2026-04-14", "UPI-NETFLIX@okaxis-monthly", 649.0, None)
DINNER = ("2026-04-15", "UPI-ZOMATO@okaxis-dinner", 250.0, None)


def sign_in(client, email):
    make_user(email)
    resp = client.post("/api/login", json={"email": email, "password": TEST_USER_PASSWORD})
    assert resp.status_code == 200


def upload(client, filename, rows) -> tuple[int, int]:
    data = post_file(client, "/api/upload", "statement", filename, make_statement_xlsx(rows)).json()
    return data["inserted"], data["skipped"]


def all_rows(table="transactions") -> list[dict]:
    with get_db() as conn:
        return conn.execute(f"SELECT * FROM {table} ORDER BY id").fetchall()


def test_dashboard_shows_only_own_data(client, no_llm):
    sign_in(client, TEST_USER_EMAIL)
    upload(client, "mine.xlsx", [DINNER])
    with get_db() as conn:
        conn.execute("UPDATE transactions SET category = 'food'")

    sign_in(client, OTHER_EMAIL)
    empty = client.get("/api/dashboard").json()
    assert empty["stats"] == {"total_spent": "₹0.00", "transaction_count": 0, "top_category": "N/A"}
    assert empty["transactions"] == empty["categories"] == empty["monthly"] == empty["uploads"] == []

    upload(client, "theirs.xlsx", [NETFLIX])
    for email, filename, note, total in [(OTHER_EMAIL, "theirs.xlsx", "monthly", 649.0),
                                         (TEST_USER_EMAIL, "mine.xlsx", "dinner", 250.0)]:
        sign_in(client, email)
        # With and without dates: both build the user filter
        for query in ("", "?start_date=2026-04-01&end_date=2026-04-30"):
            data = client.get(f"/api/dashboard{query}").json()
            assert [t["txn_note"] for t in data["transactions"]] == [note]
            assert data["stats"]["total_spent"] == f"₹{total:,.2f}"
            assert [c["value"] for c in data["categories"]] == [total]
            assert data["monthly"] == [{"month": "2026-04", "value": total}]
            assert [u["filename"] for u in data["uploads"]] == [filename]


@pytest.mark.parametrize("category", ["travel", "__auto__"])
def test_cannot_change_another_users_transaction(client, no_llm, category):
    sign_in(client, TEST_USER_EMAIL)
    upload(client, "mine.xlsx", [DINNER])
    before = all_rows()

    sign_in(client, OTHER_EMAIL)
    resp = client.post(f"/api/transactions/{before[0]['id']}/category", json={"category": category})
    assert resp.status_code == 404
    assert all_rows() == before


def test_update_categories_changes_only_own_rows(client, no_llm, monkeypatch):
    monkeypatch.setattr("app.services.categoriser._load_categories", lambda user_id: {"food": ["zomato"]})
    for email in (TEST_USER_EMAIL, OTHER_EMAIL):
        sign_in(client, email)
        upload(client, "a.xlsx", [DINNER])

    assert client.post("/api/refresh-categories").json()["updated"] == 1
    assert {r["user_id"]: r["category"] for r in all_rows()} == {
        owner_id(): None, make_user(OTHER_EMAIL): "food"}


def test_categorising_ignores_another_users_ids(db, monkeypatch):
    monkeypatch.setattr("app.services.categoriser._load_categories", lambda user_id: {"food": ["zomato"]})
    ids = insert_transactions(owner_id(), [{
        "date": "2026-04-01", "beneficiary": "ZOMATO", "txn_note": "", "withdraw_amount": 1,
        "deposit_amount": 0, "category": None}])["ids"]
    categorise_transactions(make_user(OTHER_EMAIL), ids)
    assert all_rows()[0]["category"] is None


def test_two_users_can_import_the_same_payment(client, no_llm):
    for email in (TEST_USER_EMAIL, OTHER_EMAIL):
        sign_in(client, email)
        assert upload(client, "a.xlsx", [NETFLIX]) == (1, 0)
        assert upload(client, "a.xlsx", [NETFLIX]) == (0, 1)
    assert [r["user_id"] for r in all_rows()] == [owner_id(), make_user(OTHER_EMAIL)]


def test_backfill_leaves_other_users_rows_alone(db, tmp_path):
    (tmp_path / "a.xlsx").write_bytes(make_statement_xlsx([("2026-04-01", "SHOP", 5.0, None)]))
    row = {"date": "2026-04-01", "beneficiary": "SHOP", "txn_note": "", "withdraw_amount": 5,
           "deposit_amount": 0, "category": None}
    insert_transactions(make_user(OTHER_EMAIL), [row])

    report = backfill(tmp_path, save=True)
    assert (report["files"][0]["missing"], report["unlinked"]) == (1, 0)
    assert all_rows()[0]["upload_id"] is None
    assert len(list_uploads(owner_id())) == 1


# ------------------------------------------------------------------ #
# Upgrading a database from before rows had an owner                  #
# ------------------------------------------------------------------ #

@pytest.fixture
def old_tables(db):
    """The two tables as they were before user_id. The new ones are restored afterwards."""
    with get_db() as conn:
        conn.execute("DROP TABLE transactions, uploads")
        conn.execute("""
            CREATE TABLE uploads (
                id INTEGER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
                filename TEXT NOT NULL, stored_path TEXT,
                uploaded_at TIMESTAMPTZ NOT NULL DEFAULT now(),
                rows_inserted INTEGER NOT NULL DEFAULT 0, rows_skipped INTEGER NOT NULL DEFAULT 0)
        """)
        conn.execute("""
            CREATE TABLE transactions (
                id INTEGER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
                date TEXT COLLATE "C" NOT NULL, beneficiary TEXT NOT NULL,
                txn_note TEXT NOT NULL DEFAULT '', withdraw_amount NUMERIC(14, 2) NOT NULL,
                deposit_amount NUMERIC(14, 2) NOT NULL, category TEXT, category_source TEXT,
                upload_id INTEGER REFERENCES uploads(id),
                occurrence INTEGER NOT NULL DEFAULT 1, upi_ref TEXT,
                CONSTRAINT transactions_unique UNIQUE
                    (date, beneficiary, txn_note, withdraw_amount, deposit_amount, occurrence))
        """)
    yield
    with get_db() as conn:
        conn.execute("DROP TABLE transactions, uploads")
    init_db()


def add_old_rows():
    with get_db() as conn:
        conn.execute("INSERT INTO uploads (filename, rows_inserted) VALUES ('old.xls', 2)")
        conn.execute("""
            INSERT INTO transactions (date, beneficiary, withdraw_amount, deposit_amount, category,
                                      category_source, upload_id, occurrence, upi_ref)
            VALUES ('2026-04-01', 'TEA', 20, 0, 'food', 'manual', 1, 1, '111111111111'),
                   ('2026-04-01', 'TEA', 20, 0, NULL, NULL, 1, 2, NULL)
        """)


def test_upgrade_gives_existing_rows_to_the_owner(old_tables):
    make_user(OTHER_EMAIL)
    add_old_rows()
    before = {table: all_rows(table) for table in ("uploads", "transactions")}

    for _ in range(2):  # safe to repeat
        init_db()
        for table, rows in before.items():
            assert all_rows(table) == [{**row, "user_id": owner_id()} for row in rows]

    # The new duplicate rule is in place: skipped for the owner, new for anyone else
    tea = {"date": "2026-04-01", "beneficiary": "TEA", "txn_note": "", "withdraw_amount": 20,
           "deposit_amount": 0, "category": None}
    assert insert_transactions(owner_id(), [tea])["skipped"] == 1
    assert insert_transactions(make_user(OTHER_EMAIL), [tea])["inserted"] == 1
    # Rows can no longer be saved without an owner
    with get_db() as conn:
        required = conn.execute(
            "SELECT attrelid::regclass::text AS name FROM pg_attribute WHERE attname = 'user_id' "
            "AND attnotnull AND attrelid IN ('uploads'::regclass, 'transactions'::regclass)").fetchall()
    assert len(required) == 2


@pytest.mark.parametrize("email,error", [
    ("nobody@example.com", "no user has the email 'nobody@example.com'"),
    (None, "DEV_USER_EMAIL is not set"),
])
def test_upgrade_without_an_owner_changes_nothing(old_tables, monkeypatch, email, error):
    add_old_rows()
    before = all_rows("uploads"), all_rows()
    monkeypatch.setattr(settings, "DEV_USER_EMAIL", email)
    with pytest.raises(RuntimeError, match=error):
        init_db()
    assert (all_rows("uploads"), all_rows()) == before  # no user_id column either


def test_upgrade_of_empty_tables_needs_no_owner(old_tables, monkeypatch):
    monkeypatch.setattr(settings, "DEV_USER_EMAIL", None)
    init_db()
    assert all_rows() == []
