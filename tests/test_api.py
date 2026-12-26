"""Tests for the JSON API used by the React frontend."""
import pytest

from tests.conftest import (TEST_USER_EMAIL, TEST_USER_NAME, TEST_USER_PASSWORD,
                            make_statement_xlsx, post_file)
from tests.test_routes import _insert_one, _txn_row, count_transactions, seed_transactions


@pytest.mark.parametrize("method,path", [
    ("get", "/api/me"),
    ("get", "/api/dashboard"),
    ("post", "/api/upload"),
    ("post", "/api/refresh-categories"),
    ("post", "/api/transactions/1/category"),
    ("get", "/api/categories"),
    ("put", "/api/categories"),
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


def test_login_me_logout(logged_in):
    assert logged_in.get("/api/me").json() == {
        "name": TEST_USER_NAME, "email": TEST_USER_EMAIL, "initials": "TU"}
    assert logged_in.post("/api/logout").status_code == 204
    assert logged_in.get("/api/me").status_code == 401


def test_me_when_user_was_deleted(logged_in, monkeypatch):
    import app.api.auth as auth

    monkeypatch.setattr(auth, "get_user_profile", lambda user_id: None)
    assert logged_in.get("/api/me").status_code == 401
    monkeypatch.undo()
    assert logged_in.get("/api/me").status_code == 401  # the session was cleared too


def test_dashboard_empty(logged_in):
    data = logged_in.get("/api/dashboard").json()
    assert data["stats"] == {"total_spent": "₹0.00", "transaction_count": 0, "top_category": "N/A"}
    assert data["transactions"] == data["categories"] == data["monthly"] == data["uploads"] == []
    assert "Miscellaneous" in data["category_options"]


def test_dashboard_report(logged_in):
    seed_transactions()
    data = logged_in.get("/api/dashboard?start_date=&end_date=").json()
    assert data["stats"] == {"total_spent": "₹450.00", "transaction_count": 3, "top_category": "Groceries"}
    assert [c["name"] for c in data["categories"]] == ["Groceries", "Food", "Entertainment"]
    assert data["monthly"] == [{"month": "2026-04", "value": 400.0}, {"month": "2026-05", "value": 50.0}]


def test_dashboard_date_filter(logged_in):
    seed_transactions()
    data = logged_in.get("/api/dashboard?start_date=2026-04-05&end_date=2026-04-30").json()
    assert [t["txn_note"] for t in data["transactions"]] == ["dinner"]
    assert data["stats"]["total_spent"] == "₹100.00"


def test_only_withdrawals_are_editable(logged_in):
    _insert_one(note="spend")
    _insert_one(withdraw=0.0, deposit=50.0, category=None, note="refund")
    rows = logged_in.get("/api/dashboard").json()["transactions"]
    assert {t["txn_note"]: t["is_editable"] for t in rows} == {"spend": True, "refund": False}
    # Exactly one of the two amounts is set: money out or money in
    assert all((t["withdrawn"] > 0) != (t["deposited"] > 0) for t in rows)


def test_upload_then_duplicate(logged_in, no_llm):
    content = make_statement_xlsx([("2026-04-01", "UPI-ZOMATO@okaxis-dinner", 250.0, None)])
    first = post_file(logged_in, "/api/upload", "statement", "a.xlsx", content)
    assert first.json() == {"message": "1 transactions imported successfully.", "inserted": 1, "skipped": 0}
    second = post_file(logged_in, "/api/upload", "statement", "a.xlsx", content)
    assert second.json()["message"] == "0 transactions imported. 1 duplicates skipped."
    uploads = logged_in.get("/api/dashboard").json()["uploads"]
    assert [(u["filename"], u["rows_inserted"], u["rows_skipped"]) for u in uploads] == [
        ("a.xlsx", 0, 1), ("a.xlsx", 1, 0)]


@pytest.mark.parametrize("filename,error", [
    ("notes.txt", "Please upload a valid Excel file"),
    ("bad.xlsx", "Could not read .xlsx file"),
])
def test_upload_rejects_bad_files(logged_in, no_llm, filename, error):
    resp = post_file(logged_in, "/api/upload", "statement", filename, b"not a workbook")
    assert resp.status_code == 400
    assert error in resp.json()["detail"]
    assert count_transactions() == 0
    assert logged_in.get("/api/dashboard").json()["uploads"] == []


def test_upload_without_file(logged_in, no_llm):
    assert logged_in.post("/api/upload").status_code == 400


def test_set_category_and_reset(logged_in):
    txn_id = _insert_one()
    url = f"/api/transactions/{txn_id}/category"
    assert logged_in.post(url, json={"category": "travel"}).json() == {
        "status": "ok", "category": "travel", "is_manual": True}
    assert logged_in.post(url, json={"category": "nonsense"}).status_code == 400
    assert logged_in.post(url, json={"category": "__auto__"}).json()["is_manual"] is False
    assert _txn_row(txn_id)["category"] == "travel"


def test_refresh_categories(logged_in, monkeypatch):
    import app.api.transactions as transactions

    monkeypatch.setattr(transactions, "recategorise_all_transactions", lambda user_id: 7)
    assert logged_in.post("/api/refresh-categories").json() == {"status": "ok", "updated": 7}


def test_unknown_api_address_is_404(client):
    assert client.get("/api/nope").status_code == 404
    assert client.get("/assets/nope.js").status_code == 404


@pytest.mark.parametrize("path", ["/", "/login", "/profile", "/no-such-page"])
def test_page_addresses_serve_the_react_app(client, tmp_path, monkeypatch, path):
    import app.api.frontend as frontend

    monkeypatch.setattr(frontend, "DIST_DIR", tmp_path)
    assert client.get(path).status_code == 404  # not built yet
    (tmp_path / "index.html").write_text("<html>react</html>")
    resp = client.get(path)
    assert resp.status_code == 200
    assert resp.text == "<html>react</html>"
