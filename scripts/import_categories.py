"""Replace one user's categories with the ones in a JSON file.

    python -m scripts.import_categories someone@example.com categories.json

The file has the same shape as config/categories.json: category → list of keywords.
Categories that were investments still are, if the file has the same name.
Transactions are not changed. Press "Update categories" in the app to sort them again.
"""
import argparse
import json
from pathlib import Path

from app.db.db import close_pool, get_db, get_user_by_email, init_db, insert_categories


def import_categories(email: str, path: Path) -> int:
    """Returns how many categories were saved."""
    categories = json.loads(path.read_text(encoding="utf-8"))
    if not categories:
        raise SystemExit(f"No categories in {path}")
    init_db()
    user = get_user_by_email(email)
    if user is None:
        raise SystemExit(f"No user with the email {email}")
    with get_db() as conn:
        old = conn.execute(
            "DELETE FROM categories WHERE user_id = %s RETURNING name, type", (user["id"],)).fetchall()
        insert_categories(conn, user["id"], categories, {c["name"]: c["type"] for c in old})
    return len(categories)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Replace one user's categories with a JSON file.")
    parser.add_argument("email")
    parser.add_argument("file", type=Path)
    args = parser.parse_args()
    try:
        print(f"{import_categories(args.email, args.file)} categories saved.")
    finally:
        close_pool()
