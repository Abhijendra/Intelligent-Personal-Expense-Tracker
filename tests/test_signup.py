"""Tests for creating an account."""
import uuid

import pytest

from tests.conftest import TEST_USER_EMAIL

PASSWORD = "long-enough-1"


def signup(client, **changes):
    details = {"name": "New Person", "email": f"{uuid.uuid4().hex}@example.com", "password": PASSWORD}
    return client.post("/api/signup", json=details | changes)


def test_signup_signs_in_with_own_empty_account(client):
    resp = signup(client, name="  New   Person ")
    assert resp.status_code == 201
    assert resp.json()["name"] == "New Person"
    assert client.get("/api/me").json() == resp.json()
    assert client.get("/api/dashboard").json()["transactions"] == []
    assert client.get("/api/categories").json()  # a copy of the template


def test_email_capitals_do_not_matter(client):
    email = f"Mixed.{uuid.uuid4().hex}@Example.com"
    assert signup(client, email=f" {email} ").json()["email"] == email.lower()
    assert signup(client, email=email.upper()).status_code == 409
    client.post("/api/logout")
    resp = client.post("/api/login", json={"email": email, "password": PASSWORD})
    assert resp.status_code == 200


def test_existing_email_is_refused(client):
    resp = signup(client, email=TEST_USER_EMAIL.upper())
    assert resp.status_code == 409
    assert resp.json()["detail"] == "An account with that email already exists."
    assert client.get("/api/me").status_code == 401


@pytest.mark.parametrize("changes", [
    {"name": "  "}, {"name": "x" * 81}, {"email": ""}, {"email": "no-at-sign"}, {"email": "a b@example.com"},
    {"password": "short"}, {"password": "x" * 129},
])
def test_invalid_details_are_refused(client, changes):
    resp = signup(client, **changes)
    assert resp.status_code == 400
    assert isinstance(resp.json()["detail"], str)
    assert client.get("/api/me").status_code == 401
