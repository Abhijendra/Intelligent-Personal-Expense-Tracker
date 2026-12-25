"""Statement upload and categorisation."""
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from fastapi.responses import PlainTextResponse

from app.api.deps import login_required
from app.api.schemas import CategoryChange, CategoryResult, RefreshResult, UploadResult
from app.core.config import settings
from app.core.web import flash, redirect
from app.db.db import (create_upload, delete_upload, finish_upload, get_transaction,
                       insert_transactions, reset_transaction_to_auto,
                       update_transaction_category)
from app.services.categoriser import (categorise_transactions, get_category_names,
                                      recategorise_all_transactions)
from app.services.excel_parser import parse_file

router = APIRouter()
api_router = APIRouter()

UPLOAD_DIR = settings.UPLOAD_DIR


class StatementError(Exception):
    """The uploaded statement can't be imported; the message is shown to the user."""


def import_statement(statement: UploadFile | None) -> dict:
    """Store, parse and import an uploaded statement. Raises StatementError if it can't be read."""
    # Path(...).name drops any directory parts a client may send in the filename
    filename = Path(statement.filename).name if statement and statement.filename else ""
    if Path(filename).suffix.lower() not in (".xls", ".xlsx"):
        raise StatementError("Please upload a valid Excel file (.xls or .xlsx).")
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
        raise StatementError(str(e))
    result = insert_transactions(rows, upload_id=upload_id)
    finish_upload(upload_id, str(dest), result["inserted"], result["skipped"])
    categorise_transactions(result["ids"])
    if result["skipped"]:
        message = f"{result['inserted']} transactions imported. {result['skipped']} duplicates skipped."
    else:
        message = f"{result['inserted']} transactions imported successfully."
    return {"message": message, "inserted": result["inserted"], "skipped": result["skipped"]}


@router.post("/upload", name="upload")
def upload(request: Request, _: int = Depends(login_required),
           statement: UploadFile | None = File(None)):
    try:
        flash(request, import_statement(statement)["message"], "success")
    except StatementError as e:
        flash(request, str(e), "error")
    return redirect(request, "profile")


@api_router.post("/upload", response_model=UploadResult)
def api_upload(_: int = Depends(login_required), statement: UploadFile | None = File(None)):
    try:
        return import_statement(statement)
    except StatementError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/refresh-categories", name="refresh_categories")
@api_router.post("/refresh-categories", response_model=RefreshResult)
def refresh_categories(_: int = Depends(login_required)):
    updated = recategorise_all_transactions()
    return {"status": "ok", "updated": updated}


AUTO = "__auto__"  # dropdown value meaning "let refresh manage this row again"


@router.post("/transactions/{txn_id}/category", name="set_transaction_category")
@api_router.post("/transactions/{txn_id}/category", response_model=CategoryResult)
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
