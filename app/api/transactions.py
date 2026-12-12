"""Statement upload and categorisation."""
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel

from app.api.deps import login_required
from app.core.config import settings
from app.core.web import flash, redirect
from app.db.db import (create_upload, delete_upload, finish_upload, get_transaction,
                       insert_transactions, reset_transaction_to_auto,
                       update_transaction_category)
from app.services.categoriser import (categorise_transactions, get_category_names,
                                      recategorise_all_transactions)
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
    # The upload id prefixes the stored name, so re-uploading a filename never overwrites it
    upload_id = create_upload(filename)
    dest = UPLOAD_DIR / f"{upload_id}_{filename}"
    with open(dest, "wb") as out:
        out.write(statement.file.read())
    try:
        rows = parse_file(dest)
    except ValueError as e:
        # Unreadable files are not part of the history
        dest.unlink(missing_ok=True)
        delete_upload(upload_id)
        flash(request, str(e), "error")
        return redirect(request, "profile")
    result = insert_transactions(rows, upload_id=upload_id)
    finish_upload(upload_id, str(dest), result["inserted"], result["skipped"])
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


AUTO = "__auto__"  # dropdown value meaning "let refresh manage this row again"


class CategoryChange(BaseModel):
    category: str


@router.post("/transactions/{txn_id}/category", name="set_transaction_category")
def set_transaction_category(txn_id: int, change: CategoryChange,
                             _: int = Depends(login_required)):
    txn = get_transaction(txn_id)
    if txn is None:
        raise HTTPException(status_code=404, detail="Transaction not found")
    if txn["withdraw_amount"] <= 0:
        raise HTTPException(status_code=400, detail="Only withdrawals can be categorised")

    if change.category == AUTO:
        category = reset_transaction_to_auto(txn_id)
        return {"status": "ok", "category": category or "Uncategorised", "is_manual": False}

    if change.category not in get_category_names():
        raise HTTPException(status_code=400, detail="Unknown category")
    update_transaction_category(txn_id, change.category, source="manual")
    return {"status": "ok", "category": change.category, "is_manual": True}


@router.get("/category/add", name="add_item_in_category", response_class=PlainTextResponse)
def add_item_in_category(_: int = Depends(login_required)):
    return "Add item"
