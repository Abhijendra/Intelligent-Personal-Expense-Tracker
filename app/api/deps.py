"""Shared route dependencies."""
from fastapi import Request


class LoginRequired(Exception):
    """Raised by login_required; main.py turns it into a 401 (API) or a redirect to /login."""


def login_required(request: Request) -> int:
    user_id = request.session.get("user_id")
    if not user_id:
        raise LoginRequired()
    return user_id
