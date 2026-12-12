"""Statement upload and categorisation."""
from pathlib import Path

from fastapi import APIRouter, Depends, File, Request, UploadFile
from fastapi.responses import PlainTextResponse

from app.api.deps import login_required
from app.core.config import settings
from app.core.web import flash, redirect
from app.db.db import insert_transactions
from app.services.categoriser import categorise_transactions, recategorise_all_transactions
from app.services.excel_parser import parse_file

router = APIRouter()

UPLOAD_DIR = settings.UPLOAD_DIR


@router.post("/upload", name="upload")
def upload(request: Request, _: int = Depends(login_required),
           statement: UploadFile | None = File(None)):
    # Path(...).name drops any directory parts a client may send in the filename
    filename = Path(statement.filename).name if statement and statement.filename else ""
    if Path(filename).suffix.lower() not in (".xls", ".xlsx"):
        flash(request, "Please upload a valid Excel file (.xls or .xlsx).", "error")
        return redirect(request, "profile")
    dest = UPLOAD_DIR / filename
    with open(dest, "wb") as out:
        out.write(statement.file.read())
    try:
        rows = parse_file(dest)
    except ValueError as e:
        flash(request, str(e), "error")
        return redirect(request, "profile")
    result = insert_transactions(rows)
    categorise_transactions(result["ids"])
    if result["skipped"]:
        flash(request, f"{result['inserted']} transactions imported. {result['skipped']} duplicates skipped.", "success")
    else:
        flash(request, f"{result['inserted']} transactions imported successfully.", "success")
    return redirect(request, "profile")


@router.post("/refresh-categories", name="refresh_categories")
def refresh_categories(_: int = Depends(login_required)):
    updated = recategorise_all_transactions()
    return {"status": "ok", "updated": updated}


@router.get("/category/add", name="add_item_in_category", response_class=PlainTextResponse)
def add_item_in_category(_: int = Depends(login_required)):
    return "Add item"
