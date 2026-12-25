"""Login, logout and the signed-in user."""
from fastapi import APIRouter, Depends, HTTPException, Request
from werkzeug.security import check_password_hash

from app.api.deps import login_required
from app.api.schemas import LoginRequest, User
from app.db.db import get_user_by_email
from app.services.profile import get_user_profile

router = APIRouter()


@router.post("/login", response_model=User)
def login(request: Request, credentials: LoginRequest):
    user = get_user_by_email(credentials.email)
    if user is None or not check_password_hash(user["password_hash"], credentials.password):
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    request.session["user_id"] = user["id"]
    return get_user_profile(user["id"])


@router.post("/logout", status_code=204)
def logout(request: Request):
    request.session.clear()


@router.get("/me", response_model=User)
def me(request: Request, user_id: int = Depends(login_required)):
    user = get_user_profile(user_id)
    if user is None:  # the account was removed while its session was still open
        request.session.clear()
        raise HTTPException(status_code=401, detail="Please sign in.")
    return user
