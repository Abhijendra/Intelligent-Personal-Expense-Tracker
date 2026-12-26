"""Investment categories: not spending, and money that comes back is marked by the user."""
import json

import pytest

from app.db.db import get_db, init_db, insert_transactions, list_categories
from scripts.import_categories import import_categories
from tests.conftest import TEST_USER_EMAIL, owner_id


def types() -> dict:
    return {c["name"]: c["type"] for c in list_categories(owner_id())}


def add(beneficiary, withdrawn=0, deposited=0, category=None) -> int:
    return insert_transactions(owner_id(), [{
        "date": "2026-04-01", "beneficiary": beneficiary, "txn_note": "", "withdraw_amount": withdrawn,
        "deposit_amount": deposited, "category": category}])["ids"][0]


def save_types(client, **changes):
    """Save the category list with some types changed."""
    categories = [{**c, "type": changes.get(c["name"], c["type"])} for c in client.get("/api/categories").json()]
    return client.put("/api/categories", json={"categories": categories})


def test_only_investments_starts_as_an_investment(db):
    assert [name for name, type in types().items() if type == "investment"] == ["investments"]


def test_upgrade_marks_existing_investments_once(db):
    with get_db() as conn:
        conn.execute("ALTER TABLE categories DROP COLUMN type")
        conn.execute("UPDATE categories SET name = 'Investments' WHERE name = 'investments'")
    init_db()
    assert [name for name, type in types().items() if type == "investment"] == ["Investments"]

    # The user's own choice is not undone by the next start
    with get_db() as conn:
        conn.execute("UPDATE categories SET type = 'spending'")
    init_db()
    assert set(types().values()) == {"spending"}


def test_investments_are_left_out_of_spending(logged_in):
    add("ZOMATO", withdrawn=100, category="food")
    add("SIP", withdrawn=5000, category="investments")
    add("SHOP", withdrawn=20)  # no category: still spending
    data = logged_in.get("/api/dashboard").json()
    assert data["stats"] == {"total_spent": "₹120.00", "transaction_count": 3, "top_category": "food"}
    assert [c["name"] for c in data["categories"]] == ["food", "Miscellaneous"]
    assert data["monthly"] == [{"month": "2026-04", "value": 120.0}]
    assert len(data["transactions"]) == 3
    assert data["investment_categories"] == ["investments"]


def test_the_type_can_be_changed(logged_in):
    add("SIP", withdrawn=5000, category="investments")
    assert save_types(logged_in, investments="spending", pet="investment").status_code == 200
    data = logged_in.get("/api/dashboard").json()
    assert data["investment_categories"] == ["pet"]
    assert data["stats"]["total_spent"] == "₹5,000.00"
    assert save_types(logged_in, pet="something").status_code == 422


def test_money_received_can_only_be_an_investment_coming_back(logged_in):
    url = f"/api/transactions/{add('FUND HOUSE', deposited=900)}/category"
    assert logged_in.post(url, json={"category": "food"}).status_code == 400

    resp = logged_in.post(url, json={"category": "investments"})
    assert resp.json() == {"status": "ok", "category": "investments", "is_manual": True}
    logged_in.post("/api/refresh-categories")
    assert logged_in.get("/api/dashboard").json()["transactions"][0]["category"] == "investments"

    logged_in.post(url, json={"category": "__auto__"})
    [txn] = logged_in.get("/api/dashboard").json()["transactions"]
    assert (txn["category"], txn["is_manual"]) == ("Uncategorised", False)


@pytest.mark.parametrize("name,expected", [("pet", "investment"), ("investments", "investment"), ("food", "spending")])
def test_import_keeps_the_types(db, tmp_path, name, expected):
    with get_db() as conn:
        conn.execute("UPDATE categories SET type = 'investment' WHERE name = 'pet'")
    path = tmp_path / "mine.json"
    path.write_text(json.dumps({name: []}))
    import_categories(TEST_USER_EMAIL, path)
    assert types() == {name: expected}
