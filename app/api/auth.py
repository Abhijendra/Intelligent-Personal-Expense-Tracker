"""Login and logout."""
from fastapi import APIRouter, Form, Request
from werkzeug.security import check_password_hash

from app.core.web import redirect, render
from app.db.db import get_user_by_email

router = APIRouter()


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
