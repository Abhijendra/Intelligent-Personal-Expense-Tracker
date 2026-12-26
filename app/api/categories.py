"""The signed-in user's own categories and keywords."""
from fastapi import APIRouter, Depends, HTTPException

from app.api.deps import login_required
from app.api.schemas import CategoriesSaved, CategoriesUpdate, Category
from app.db.db import CategoriesChanged, list_categories, save_categories
from app.services.categoriser import MISC_CATEGORY, recategorise_all_transactions

router = APIRouter()

# Words with a special meaning: AUTO in transactions.py, SKIP in the AI prompt
RESERVED_NAMES = {MISC_CATEGORY.lower(), "uncategorised", "skip", "__auto__"}
MAX_NAME = 40
MIN_KEYWORD, MAX_KEYWORD = 2, 100


def _same_name(name: str) -> str:
    """Names with the same result look the same on screen: "personal-care", "Personal care"."""
    return " ".join(name.replace("-", " ").replace("_", " ").lower().split())


def _clean_keywords(keywords: list[str]) -> list[str]:
    """Trimmed, and without repeats. Raises ValueError if one is too short or too long."""
    unique = {}
    for keyword in (k.strip() for k in keywords):
        if not MIN_KEYWORD <= len(keyword) <= MAX_KEYWORD:
            raise ValueError(f"Keywords must have {MIN_KEYWORD} to {MAX_KEYWORD} characters.")
        unique.setdefault(keyword.lower(), keyword)
    return list(unique.values())


def check_categories(update: CategoriesUpdate) -> list[dict]:
    """The categories ready to save. Raises ValueError with a message for the user."""
    if not update.categories:
        raise ValueError("Keep at least one category.")
    cleaned, seen = [], set()
    for category in update.categories:
        name = " ".join(category.name.split())
        key = _same_name(name)
        if not key:
            raise ValueError("Every category needs a name.")
        if len(name) > MAX_NAME:
            raise ValueError(f"Category names can have up to {MAX_NAME} characters.")
        if key in RESERVED_NAMES or name.lower() in RESERVED_NAMES:
            raise ValueError(f"“{name}” is a reserved name. Please choose another.")
        if key in seen:
            raise ValueError(f"You have two categories named “{name}”.")
        seen.add(key)
        cleaned.append({"id": category.id, "name": name, "type": category.type,
                        "keywords": _clean_keywords(category.keywords)})

    targets = {c["name"] for c in cleaned} | {MISC_CATEGORY, None}
    if any(d.move_to not in targets for d in update.deleted):
        raise ValueError("Transactions can only be moved to one of your categories.")
    return cleaned


@router.get("/categories", response_model=list[Category])
def get_categories(user_id: int = Depends(login_required)):
    return list_categories(user_id)


@router.put("/categories", response_model=CategoriesSaved)
def update_categories(update: CategoriesUpdate, user_id: int = Depends(login_required)):
    try:
        categories = check_categories(update)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    try:
        save_categories(user_id, categories, {d.id: d.move_to for d in update.deleted})
    except CategoriesChanged:
        raise HTTPException(
            status_code=409,
            detail="Your categories were changed somewhere else. Reload the page and try again.")
    updated = recategorise_all_transactions(user_id)
    return {"categories": list_categories(user_id), "updated": updated}
