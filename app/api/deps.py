"""Shared route dependencies."""
from fastapi import HTTPException, Request


def login_required(request: Request) -> int:
    user_id = request.session.get("user_id")
    if not user_id:
        raise HTTPException(status_code=401, detail="Please sign in.")
    return user_id
