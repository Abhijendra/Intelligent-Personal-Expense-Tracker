"""Creating an account, login, logout and the signed-in user."""
import re

from fastapi import APIRouter, Depends, HTTPException, Request
from werkzeug.security import check_password_hash

from app.api.deps import login_required
from app.api.schemas import LoginRequest, SignupRequest, User
from app.db.db import get_user_by_email
from app.services.profile import get_user_profile
from app.services.users import register

router = APIRouter()

EMAIL_PATTERN = re.compile(r"[^@\s]+@[^@\s]+")
MAX_NAME, MAX_EMAIL = 80, 254
MIN_PASSWORD, MAX_PASSWORD = 8, 128


def check_signup(details: SignupRequest) -> tuple[str, str]:
    """The name and email ready to save. Raises ValueError with a message for the user."""
    name = " ".join(details.name.split())
    email = details.email.strip().lower()
    if not name:
        raise ValueError("Please enter your name.")
    if len(name) > MAX_NAME:
        raise ValueError(f"Names can have up to {MAX_NAME} characters.")
    if len(email) > MAX_EMAIL or not EMAIL_PATTERN.fullmatch(email):
        raise ValueError("Please enter a valid email address.")
    if not MIN_PASSWORD <= len(details.password) <= MAX_PASSWORD:
        raise ValueError(f"Passwords must have {MIN_PASSWORD} to {MAX_PASSWORD} characters.")
    return name, email


@router.post("/signup", response_model=User, status_code=201)
def signup(request: Request, details: SignupRequest):
    """Create an account and sign in to it."""
    try:
        name, email = check_signup(details)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    user_id = register(name, email, details.password)
    if user_id is None:
        raise HTTPException(status_code=409, detail="An account with that email already exists.")
    request.session["user_id"] = user_id
    return get_user_profile(user_id)


@router.post("/login", response_model=User)
def login(request: Request, credentials: LoginRequest):
    user = get_user_by_email(credentials.email.strip())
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
