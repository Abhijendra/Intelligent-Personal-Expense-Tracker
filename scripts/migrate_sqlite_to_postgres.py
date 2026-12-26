"""Copy the old SQLite data into PostgreSQL. Run once, before uploading anything new:

    python -m scripts.migrate_sqlite_to_postgres [path/to/app.db]

The SQLite file is only read. Everything is copied in one transaction, so a
failure leaves PostgreSQL unchanged. The old data had no owner, so it goes to the
DEV_USER_EMAIL account, which must be one of the copied users or already exist.
"""
import sqlite3
import sys
from pathlib import Path

from app.core.config import BASE_DIR
from app.db.db import close_pool, get_db, get_owner_id, init_db

TXN_COLUMNS = ("id, date, beneficiary, txn_note, withdraw_amount, deposit_amount, "
               "category, category_source, upload_id")
UPLOAD_COLUMNS = "id, filename, stored_path, uploaded_at, rows_inserted, rows_skipped"


def as_utc(timestamp: str) -> str:
    """SQLite stored UTC times without saying so; tell PostgreSQL."""
    return f"{timestamp}+00"


def migrate(sqlite_path: Path) -> dict:
    # mode=ro: never modify the old database, or create one if the path is wrong
    old = sqlite3.connect(f"{sqlite_path.resolve().as_uri()}?mode=ro", uri=True)
    try:
        users = old.execute("SELECT name, email, password_hash, created_at FROM users ORDER BY id").fetchall()
        uploads = old.execute(f"SELECT {UPLOAD_COLUMNS} FROM uploads ORDER BY id").fetchall()
        transactions = old.execute(f"SELECT {TXN_COLUMNS} FROM transactions ORDER BY id").fetchall()
    finally:
        old.close()

    init_db()
    with get_db() as conn:
        for table in ("transactions", "uploads"):
            if conn.execute(f"SELECT 1 FROM {table} LIMIT 1").fetchone():
                raise SystemExit(f"PostgreSQL already has rows in '{table}'; nothing was copied.")

        cur = conn.cursor()
        # Users get new ids (nothing in the old data refers to them). The developer user may
        # already exist if the app was started first, so existing emails are kept.
        cur.executemany(
            "INSERT INTO users (name, email, password_hash, created_at) VALUES (%s, %s, %s, %s) "
            "ON CONFLICT (email) DO NOTHING",
            [(name, email, pw, as_utc(created)) for name, email, pw, created in users],
        )
        owner_id = get_owner_id(conn)
        # Uploads and transactions keep their ids: they link to each other and to stored files
        cur.executemany(
            f"INSERT INTO uploads (user_id, {UPLOAD_COLUMNS}) VALUES (%s, %s, %s, %s, %s, %s, %s)",
            [(owner_id, id_, name, path, as_utc(at), ins, skip) for id_, name, path, at, ins, skip in uploads],
        )
        cur.executemany(
            f"INSERT INTO transactions (user_id, {TXN_COLUMNS}) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
            [(owner_id, *row) for row in transactions],
        )
        # Copying explicit ids doesn't advance the id counters, so do it here
        for table, rows in (("uploads", uploads), ("transactions", transactions)):
            if rows:
                conn.execute("SELECT setval(pg_get_serial_sequence(%s, 'id'), %s)", (table, rows[-1][0]))

    return {"users": len(users), "uploads": len(uploads), "transactions": len(transactions)}


if __name__ == "__main__":
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else BASE_DIR / "data" / "app.db"
    if not path.is_file():
        raise SystemExit(f"No SQLite database at {path}")
    try:
        counts = migrate(path)
    finally:
        close_pool()
    print("Copied " + ", ".join(f"{n} {table}" for table, n in counts.items()))
