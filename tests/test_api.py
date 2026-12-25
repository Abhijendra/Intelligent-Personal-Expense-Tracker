"""Tests for the JSON API used by the React frontend."""
import pytest

from tests.conftest import (TEST_USER_EMAIL, TEST_USER_NAME, TEST_USER_PASSWORD,
                            make_statement_xlsx, post_file)
from tests.test_routes import _insert_one, _txn_row, count_transactions, no_llm, seed_transactions  # noqa: F401


@pytest.fixture
def signed_in(client):
    resp = client.post("/api/login", json={"email": TEST_USER_EMAIL, "password": TEST_USER_PASSWORD})
    assert resp.status_code == 200
    return client


@pytest.mark.parametrize("method,path", [
    ("get", "/api/me"),
    ("get", "/api/dashboard"),
    ("post", "/api/upload"),
    ("post", "/api/refresh-categories"),
    ("post", "/api/transactions/1/category"),
])
def test_requires_login(client, method, path):
    kwargs = {"json": {"category": "food"}} if path.endswith("/category") else {}
    assert getattr(client, method)(path, **kwargs).status_code == 401


@pytest.mark.parametrize("email,password", [
    (TEST_USER_EMAIL, "nope"), ("ghost@example.com", "x"), ("", ""),
])
def test_login_failure(client, email, password):
    resp = client.post("/api/login", json={"email": email, "password": password})
    assert resp.status_code == 401
    assert resp.json()["detail"] == "Invalid email or password."


def test_login_me_logout(signed_in):
    assert signed_in.get("/api/me").json() == {
        "name": TEST_USER_NAME, "email": TEST_USER_EMAIL, "initials": "TU"}
    assert signed_in.post("/api/logout").status_code == 204
    assert signed_in.get("/api/me").status_code == 401


def test_me_when_user_was_deleted(signed_in, monkeypatch):
    import app.api.auth as auth

    monkeypatch.setattr(auth, "get_user_profile", lambda user_id: None)
    assert signed_in.get("/api/me").status_code == 401
    monkeypatch.undo()
    assert signed_in.get("/api/me").status_code == 401  # the session was cleared too


def test_dashboard_empty(signed_in):
    data = signed_in.get("/api/dashboard").json()
    assert data["stats"] == {"total_spent": "₹0.00", "transaction_count": 0, "top_category": "N/A"}
    assert data["transactions"] == data["categories"] == data["monthly"] == data["uploads"] == []
    assert "Miscellaneous" in data["category_options"]


def test_dashboard_report(signed_in):
    seed_transactions()
    data = signed_in.get("/api/dashboard?start_date=&end_date=").json()
    assert data["stats"] == {"total_spent": "₹450.00", "transaction_count": 3, "top_category": "Groceries"}
    assert [c["name"] for c in data["categories"]] == ["Groceries", "Food", "Entertainment"]
    assert data["monthly"] == [{"month": "2026-04", "value": 400.0}, {"month": "2026-05", "value": 50.0}]


def test_dashboard_date_filter(signed_in):
    seed_transactions()
    data = signed_in.get("/api/dashboard?start_date=2026-04-05&end_date=2026-04-30").json()
    assert [t["txn_note"] for t in data["transactions"]] == ["dinner"]
    assert data["stats"]["total_spent"] == "₹100.00"


def test_only_withdrawals_are_editable(signed_in):
    _insert_one(note="spend")
    _insert_one(withdraw=0.0, deposit=50.0, category=None, note="refund")
    rows = signed_in.get("/api/dashboard").json()["transactions"]
    assert {t["txn_note"]: t["is_editable"] for t in rows} == {"spend": True, "refund": False}


def test_upload_then_duplicate(signed_in, no_llm):  # noqa: F811
    content = make_statement_xlsx([("2026-04-01", "UPI-ZOMATO@okaxis-dinner", 250.0, None)])
    first = post_file(signed_in, "/api/upload", "statement", "a.xlsx", content)
    assert first.json() == {"message": "1 transactions imported successfully.", "inserted": 1, "skipped": 0}
    second = post_file(signed_in, "/api/upload", "statement", "a.xlsx", content)
    assert second.json()["message"] == "0 transactions imported. 1 duplicates skipped."
    uploads = signed_in.get("/api/dashboard").json()["uploads"]
    assert [(u["filename"], u["rows_inserted"], u["rows_skipped"]) for u in uploads] == [
        ("a.xlsx", 0, 1), ("a.xlsx", 1, 0)]


@pytest.mark.parametrize("filename,error", [
    ("notes.txt", "Please upload a valid Excel file"),
    ("bad.xlsx", "Could not read .xlsx file"),
])
def test_upload_rejects_bad_files(signed_in, no_llm, filename, error):  # noqa: F811
    resp = post_file(signed_in, "/api/upload", "statement", filename, b"not a workbook")
    assert resp.status_code == 400
    assert error in resp.json()["detail"]
    assert count_transactions() == 0
    assert signed_in.get("/api/dashboard").json()["uploads"] == []


def test_upload_without_file(signed_in, no_llm):  # noqa: F811
    assert signed_in.post("/api/upload").status_code == 400


def test_set_category_and_reset(signed_in):
    txn_id = _insert_one()
    url = f"/api/transactions/{txn_id}/category"
    assert signed_in.post(url, json={"category": "travel"}).json() == {
        "status": "ok", "category": "travel", "is_manual": True}
    assert signed_in.post(url, json={"category": "nonsense"}).status_code == 400
    assert signed_in.post(url, json={"category": "__auto__"}).json()["is_manual"] is False
    assert _txn_row(txn_id)["category"] == "travel"


def test_refresh_categories(signed_in, monkeypatch):
    import app.api.transactions as transactions

    monkeypatch.setattr(transactions, "recategorise_all_transactions", lambda: 7)
    assert signed_in.post("/api/refresh-categories").json() == {"status": "ok", "updated": 7}
