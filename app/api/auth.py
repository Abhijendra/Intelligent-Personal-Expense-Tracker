"""Login and logout."""
from fastapi import APIRouter, Depends, Form, HTTPException, Request
from werkzeug.security import check_password_hash

from app.api.deps import LoginRequired, login_required
from app.api.schemas import LoginRequest, User
from app.core.web import redirect, render
from app.db.db import get_user_by_email
from app.services.profile import get_user_profile

router = APIRouter()
api_router = APIRouter()


@api_router.post("/login", response_model=User)
def api_login(request: Request, credentials: LoginRequest):
    user = get_user_by_email(credentials.email)
    if user is None or not check_password_hash(user["password_hash"], credentials.password):
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    request.session["user_id"] = user["id"]
    request.session["user_name"] = user["name"]
    return get_user_profile(user["id"])


@api_router.post("/logout", status_code=204)
def api_logout(request: Request):
    request.session.clear()


@api_router.get("/me", response_model=User)
def me(request: Request, user_id: int = Depends(login_required)):
    user = get_user_profile(user_id)
    if user is None:  # the account was removed while its session was still open
        request.session.clear()
        raise LoginRequired()
    return user


@router.get("/login", name="login")
def login_form(request: Request):
    if request.session.get("user_id"):
        return redirect(request, "profile")
    return render(request, "login.html")


@router.post("/login")
def login(request: Request, email: str = Form(""), password: str = Form("")):
    if request.session.get("user_id"):
        return redirect(request, "profile")
    user = get_user_by_email(email)
    if user is None or not check_password_hash(user["password_hash"], password):
        return render(request, "login.html", error="Invalid email or password.")
    request.session["user_id"] = user["id"]
    request.session["user_name"] = user["name"]
    return redirect(request, "profile")


@router.get("/logout", name="logout")
def logout(request: Request):
    request.session.clear()
    return redirect(request, "landing")
