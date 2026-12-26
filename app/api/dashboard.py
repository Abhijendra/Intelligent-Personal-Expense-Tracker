"""Everything the dashboard page shows."""
from fastapi import APIRouter, Depends

from app.api.deps import login_required
from app.api.schemas import Dashboard
from app.db.db import list_uploads
from app.services.categoriser import get_category_names, get_investment_names
from app.services.profile import get_spending_report

router = APIRouter()


@router.get("/dashboard", response_model=Dashboard)
def dashboard(user_id: int = Depends(login_required), start_date: str = "", end_date: str = ""):
    report = get_spending_report(user_id, start_date.strip(), end_date.strip())
    return {**report, "category_options": get_category_names(user_id),
            "investment_categories": get_investment_names(user_id),
            "uploads": list_uploads(user_id)}
