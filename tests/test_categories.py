"""Each user's own categories: the template, editing, and what happens to transactions."""
import json

import pytest

from app.db.db import (get_db, init_db, insert_transactions, list_categories, load_category_template,
                       update_transaction_category)
from app.services.categoriser import keyword_matches, recategorise_all_transactions
from scripts.import_categories import import_categories
from tests.conftest import TEST_USER_EMAIL, TEST_USER_PASSWORD, make_user, owner_id

OTHER_EMAIL = "other@example.com"


def names_and_keywords(user_id) -> dict:
    return {c["name"]: c["keywords"] for c in list_categories(user_id)}


def add_txn(user_id, beneficiary, category=None, source=None) -> int:
    txn_id = insert_transactions(user_id, [{
        "date": "2026-04-01", "beneficiary": beneficiary, "txn_note": "", "withdraw_amount": 10,
        "deposit_amount": 0, "category": None}])["ids"][0]
    if category:
        update_transaction_category(user_id, txn_id, category, source=source)
    return txn_id


def result(txn_id) -> tuple:
    with get_db() as conn:
        row = conn.execute("SELECT category, category_source FROM transactions WHERE id = %s",
                           (txn_id,)).fetchone()
    return row["category"], row["category_source"]


@pytest.fixture
def three(logged_in):
    """The signed-in user has only food, travel and pet. Returns their ids by name."""
    old = logged_in.get("/api/categories").json()
    resp = logged_in.put("/api/categories", json={
        "categories": [{"name": "food", "keywords": ["zomato"], "type": "spending"},
                       {"name": "travel", "keywords": ["indigo"], "type": "spending"},
                       {"name": "pet", "keywords": [], "type": "spending"}],
        "deleted": [{"id": c["id"]} for c in old]})
    assert resp.status_code == 200
    return {c["name"]: c["id"] for c in resp.json()["categories"]}


def save(client, categories, deleted=(), investments=()):
    return client.put("/api/categories", json={
        "categories": [{"id": id, "name": name, "keywords": keywords,
                        "type": "investment" if name in investments else "spending"}
                       for id, name, keywords in categories],
        "deleted": [{"id": id, "move_to": target} for id, target in deleted]})


# ------------------------------------------------------------------ #
# Template                                                           #
# ------------------------------------------------------------------ #

def test_new_users_get_the_template_and_later_starts_change_nothing(db):
    user_id = make_user("new@example.com")
    assert list(names_and_keywords(user_id).items()) == list(load_category_template().items())

    with get_db() as conn:
        conn.execute("DELETE FROM categories WHERE user_id = %s AND name != 'food'", (user_id,))
    init_db()
    assert list(names_and_keywords(user_id)) == ["food"]


def test_users_without_categories_get_the_template_on_startup(db):
    with get_db() as conn:
        conn.execute("DELETE FROM categories WHERE user_id = %s", (owner_id(),))
    init_db()
    assert names_and_keywords(owner_id()) == load_category_template()


def test_import_replaces_one_users_list(db, tmp_path):
    other = make_user(OTHER_EMAIL)
    path = tmp_path / "mine.json"
    path.write_text(json.dumps({"rent": ["landlord"], "food": []}))
    assert import_categories(TEST_USER_EMAIL, path) == 2
    assert list(names_and_keywords(owner_id()).items()) == [("rent", ["landlord"]), ("food", [])]
    assert names_and_keywords(other) == load_category_template()


# ------------------------------------------------------------------ #
# Editing                                                            #
# ------------------------------------------------------------------ #

def test_add_reorder_and_edit_keywords(logged_in, three):
    resp = save(logged_in, [(three["pet"], "pet", [" vet ", "VET", "dog food"]), (None, "Rent & bills", ["landlord"]),
                            (three["food"], "food", []), (three["travel"], "travel", [])])
    assert resp.status_code == 200
    assert [(c["name"], c["keywords"]) for c in logged_in.get("/api/categories").json()] == [
        ("pet", ["vet", "dog food"]), ("Rent & bills", ["landlord"]), ("food", []), ("travel", [])]
    assert logged_in.get("/api/dashboard").json()["category_options"] == [
        "pet", "Rent & bills", "food", "travel", "Miscellaneous"]


def test_rename_also_renames_transactions_even_when_swapping(logged_in, three):
    user_id = owner_id()
    manual = add_txn(user_id, "A", "food", "manual")
    llm = add_txn(user_id, "B", "travel", "llm")
    other = add_txn(make_user(OTHER_EMAIL), "A", "food", "manual")

    assert save(logged_in, [(three["food"], "travel", []), (three["travel"], "food", []),
                            (three["pet"], "pet", [])]).status_code == 200
    assert result(manual) == ("travel", "manual")
    assert result(llm) == ("food", "llm")
    assert result(other) == ("food", "manual")


def test_delete_moves_or_clears_transactions(logged_in, three):
    in_food = add_txn(owner_id(), "A", "food", "llm")
    in_travel = add_txn(owner_id(), "B", "travel", "manual")
    assert save(logged_in, [(three["pet"], "pets", [])],
                deleted=[(three["food"], "pets"), (three["travel"], None)]).status_code == 200
    assert result(in_food) == ("pets", "manual")
    assert result(in_travel) == (None, None)


def test_saving_sorts_again(logged_in, three):
    lost, found = add_txn(owner_id(), "ZOMATO", "food", "keyword"), add_txn(owner_id(), "SWIGGY")
    resp = save(logged_in, [(three["food"], "food", ["swiggy"]), (three["travel"], "travel", []),
                            (three["pet"], "pet", [])])
    assert resp.json()["updated"] == 2
    assert result(lost) == (None, None)
    assert result(found) == ("food", "keyword")


@pytest.mark.parametrize("names,error", [
    ([], "at least one"),
    (["  "], "needs a name"),
    (["x" * 41], "up to 40"),
    (["miscellaneous"], "reserved"),
    (["Uncategorised"], "reserved"),
    (["Skip"], "reserved"),
    (["__auto__"], "reserved"),
    (["personal-care", "Personal Care"], "two categories"),
])
def test_bad_names_are_refused(logged_in, names, error):
    before = list_categories(owner_id())
    resp = save(logged_in, [(None, name, []) for name in names], [(c["id"], None) for c in before])
    assert resp.status_code == 400 and error in resp.json()["detail"]
    assert list_categories(owner_id()) == before


def test_bad_keywords_and_move_targets_are_refused(logged_in, three):
    rest = [(three["travel"], "travel", []), (three["pet"], "pet", [])]
    for keyword in ("", " a ", "x" * 101):
        assert save(logged_in, [(three["food"], "food", [keyword]), *rest]).status_code == 400
    assert save(logged_in, rest, [(three["food"], "nowhere")]).status_code == 400
    assert list(names_and_keywords(owner_id())) == ["food", "travel", "pet"]


def test_out_of_date_or_someone_elses_categories_are_refused(logged_in, three):
    mine = [(id, name, []) for name, id in three.items()]
    theirs = list_categories(make_user(OTHER_EMAIL))
    their_id = theirs[0]["id"]
    before = list_categories(owner_id())
    for categories, deleted in [(mine[:2], []),                       # one is missing
                                (mine + mine[:1], []),                # repeated (also a repeated name)
                                (mine + [(their_id, "stolen", [])], []),
                                (mine, [(their_id, None)])]:
        assert save(logged_in, categories, deleted).status_code in (400, 409)
    assert list_categories(owner_id()) == before
    assert list_categories(make_user(OTHER_EMAIL)) == theirs


def test_each_user_picks_from_their_own_list(client):
    make_user(OTHER_EMAIL)
    ids = {email: add_txn(make_user(email), "SHOP") for email in (TEST_USER_EMAIL, OTHER_EMAIL)}

    def sign_in(email):
        client.post("/api/login", json={"email": email, "password": TEST_USER_PASSWORD})

    sign_in(TEST_USER_EMAIL)
    current = [(c["id"], c["name"], c["keywords"]) for c in client.get("/api/categories").json()]
    assert save(client, [*current, (None, "hobby", [])]).status_code == 200
    url = "/api/transactions/{}/category"
    assert client.post(url.format(ids[TEST_USER_EMAIL]), json={"category": "hobby"}).status_code == 200
    sign_in(OTHER_EMAIL)
    assert client.post(url.format(ids[OTHER_EMAIL]), json={"category": "hobby"}).status_code == 400


# ------------------------------------------------------------------ #
# Matching                                                           #
# ------------------------------------------------------------------ #

@pytest.mark.parametrize("keyword,text,expected", [
    ("RD", "CREDIT CARD", False), ("RD", "rd-instalment", True), ("RD", "MONTHLY RD", True),
    ("egg", "12 EGGS", True), ("egg", "eggplant", False), ("gas", "GAS_BILL2", True),
    ("M2M", "m2m ferry", True), ("uber", "UBERINDIA", True), ("a.b", "axb", False),
])
def test_keyword_matches(keyword, text, expected):
    assert keyword_matches(keyword, text) is expected


def test_sorting_again_keeps_manual_llm_and_old_rows(db):
    user_id = owner_id()
    rows = {source: add_txn(user_id, f"NOTHING {source}", "travel", source)
            for source in ("manual", "llm", None, "keyword")}
    assert recategorise_all_transactions(user_id) == 1
    assert [result(rows[s]) for s in ("manual", "llm", None)] == [
        ("travel", "manual"), ("travel", "llm"), ("travel", None)]
    assert result(rows["keyword"]) == (None, None)


def test_only_rows_that_change_category_are_counted(db):
    old = add_txn(owner_id(), "ZOMATO", "food", None)
    assert recategorise_all_transactions(owner_id()) == 0
    assert result(old) == ("food", "keyword")
