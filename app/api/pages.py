"""Public pages."""
from fastapi import APIRouter, Request

from app.core.web import render

router = APIRouter()


@router.get("/", name="landing")
def landing(request: Request):
    return render(request, "landing.html")


@router.get("/terms", name="terms")
def terms(request: Request):
    return render(request, "terms.html")


@router.get("/privacy", name="privacy")
def privacy(request: Request):
    return render(request, "privacy.html")
