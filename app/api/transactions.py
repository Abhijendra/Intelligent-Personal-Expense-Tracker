"""Statement upload and categorisation."""
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile

from app.api.deps import login_required
from app.api.schemas import CategoryChange, CategoryResult, RefreshResult, UploadResult
from app.db.db import (create_upload, finish_upload, get_transaction,
                       insert_transactions, reset_transaction_to_auto,
                       update_transaction_category)
from app.services.categoriser import (categorise_transactions, get_category_names,
                                      get_investment_names,
                                      recategorise_all_transactions)
from app.services.excel_parser import parse_file

router = APIRouter()


class StatementError(Exception):
    """The uploaded statement can't be imported; the message is shown to the user."""


def import_statement(user_id: int, statement: UploadFile | None) -> dict:
    """Parse and import a user's statement. Raises StatementError if it can't be read.

    The Excel file is sensitive, so it is never kept: only its rows are stored.
    """
    # Path(...).name drops any directory parts a client may send in the filename
    filename = Path(statement.filename).name if statement and statement.filename else ""
    if Path(filename).suffix.lower() not in (".xls", ".xlsx"):
        raise StatementError("Please upload a valid Excel file (.xls or .xlsx).")
    # Only this user can read the temporary folder, and it is deleted when the
    # block ends, even if parsing fails
    with TemporaryDirectory(prefix="spendly-") as folder:
        path = Path(folder) / f"statement{Path(filename).suffix}"
        path.write_bytes(statement.file.read())
        try:
            rows = parse_file(path)
        except ValueError as e:
            raise StatementError(str(e))
    # Recorded only now, so unreadable files are not part of the history
    upload_id = create_upload(user_id, filename)
    result = insert_transactions(user_id, rows, upload_id=upload_id)
    finish_upload(upload_id, result["inserted"], result["skipped"])
    categorise_transactions(user_id, result["ids"])
    if result["skipped"]:
        message = f"{result['inserted']} transactions imported. {result['skipped']} duplicates skipped."
    else:
        message = f"{result['inserted']} transactions imported successfully."
    return {"message": message, "inserted": result["inserted"], "skipped": result["skipped"]}


@router.post("/upload", response_model=UploadResult)
def upload(user_id: int = Depends(login_required), statement: UploadFile | None = File(None)):
    try:
        return import_statement(user_id, statement)
    except StatementError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/refresh-categories", response_model=RefreshResult)
def refresh_categories(user_id: int = Depends(login_required)):
    updated = recategorise_all_transactions(user_id)
    return {"status": "ok", "updated": updated}


AUTO = "__auto__"  # dropdown value meaning "let refresh manage this row again"


def _set_deposit_category(user_id: int, txn_id: int, category: str) -> dict:
    """Money received has no category, unless it is the user's own investment coming back."""
    if category == AUTO:
        update_transaction_category(user_id, txn_id, None, source=None)
        return {"status": "ok", "category": "Uncategorised", "is_manual": False}
    if category not in get_investment_names(user_id):
        raise HTTPException(status_code=400, detail="Money received can only go into an investment category")
    update_transaction_category(user_id, txn_id, category, source="manual")
    return {"status": "ok", "category": category, "is_manual": True}


@router.post("/transactions/{txn_id}/category", response_model=CategoryResult)
def set_transaction_category(txn_id: int, change: CategoryChange,
                             user_id: int = Depends(login_required)):
    txn = get_transaction(user_id, txn_id)
    if txn is None:
        raise HTTPException(status_code=404, detail="Transaction not found")
    if txn["withdraw_amount"] <= 0:
        return _set_deposit_category(user_id, txn_id, change.category)

    if change.category == AUTO:
        category = reset_transaction_to_auto(user_id, txn_id)
        return {"status": "ok", "category": category or "Uncategorised", "is_manual": False}

    if change.category not in get_category_names(user_id):
        raise HTTPException(status_code=400, detail="Unknown category")
    update_transaction_category(user_id, txn_id, change.category, source="manual")
    return {"status": "ok", "category": change.category, "is_manual": True}
