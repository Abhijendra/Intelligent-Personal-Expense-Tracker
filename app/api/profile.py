"""Dashboard page."""
from fastapi import APIRouter, Depends, Request

from app.api.deps import login_required
from app.api.schemas import Dashboard
from app.core.web import redirect, render
from app.db.db import list_uploads
from app.services.categoriser import get_category_names
from app.services.profile import get_spending_report, get_user_profile

router = APIRouter()
api_router = APIRouter()


@api_router.get("/dashboard", response_model=Dashboard)
def dashboard(_: int = Depends(login_required), start_date: str = "", end_date: str = ""):
    report = get_spending_report(start_date.strip(), end_date.strip())
    return {**report, "category_options": get_category_names(), "uploads": list_uploads()}


@router.get("/profile", name="profile")
def profile(request: Request, user_id: int = Depends(login_required),
            start_date: str = "", end_date: str = ""):
    user = get_user_profile(user_id)
    if user is None:
        request.session.clear()
        return redirect(request, "login")

    start_date, end_date = start_date.strip(), end_date.strip()
    report = get_spending_report(start_date, end_date)
    chart_data = {
        "categories": [{"name": c["name"], "value": c["value"], "is_misc": c["is_misc"]}
                       for c in report["categories"]],
        "monthly": report["monthly"],
    }
    return render(request, "profile.html", user=user, **report, chart_data=chart_data,
                  start_date=start_date, end_date=end_date,
                  category_options=get_category_names(), uploads=list_uploads())
