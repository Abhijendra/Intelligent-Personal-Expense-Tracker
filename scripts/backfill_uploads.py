"""Rebuild upload history from Excel files kept before the app recorded uploads.

    python -m scripts.backfill_uploads            # preview: saves nothing
    python -m scripts.backfill_uploads --save     # save it
    python -m scripts.backfill_uploads --show-duplicates   # only list repeated rows

Adds one `uploads` row per file and links existing transactions to it. It never
adds or deletes transactions, and the files are only read. The upload time is the
file's last-modified time. Files are handled oldest first, so a transaction found
in several files is linked to the oldest one. Running it again skips saved files.
Everything belongs to the DEV_USER_EMAIL account; other users' rows are left alone.
"""
import argparse
from datetime import datetime, timezone
from pathlib import Path

from app.core.config import BASE_DIR
from app.db.db import close_pool, get_db, get_owner_id, init_db
from app.services.excel_parser import parse_file

# The columns that identify a transaction, as in the table's UNIQUE constraint
SAME_TRANSACTION = ("user_id = %s AND date = %s AND beneficiary = %s AND txn_note = %s "
                    "AND withdraw_amount = %s::numeric(14, 2) AND deposit_amount = %s::numeric(14, 2) "
                    "AND occurrence = %s")


def excel_files(folder: Path) -> list[Path]:
    """The Excel files in a folder, oldest first."""
    paths = [p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in (".xls", ".xlsx")]
    return sorted(paths, key=lambda p: (p.stat().st_mtime, p.name))


def link_file(conn, user_id: int, path: Path, uploaded_at: datetime) -> dict:
    """Record one file and link its transactions. Raises ValueError if it can't be read."""
    rows = parse_file(path)
    upload_id = conn.execute(
        "INSERT INTO uploads (user_id, filename, uploaded_at) VALUES (%s, %s, %s) RETURNING id",
        (user_id, path.name, uploaded_at),
    ).fetchone()["id"]

    imported = duplicates = missing = 0
    for r in rows:
        key = (user_id, r["date"], r["beneficiary"], r["txn_note"] or "", r["withdraw_amount"],
               r["deposit_amount"], r["occurrence"])
        linked = conn.execute(
            f"UPDATE transactions SET upload_id = %s WHERE upload_id IS NULL AND {SAME_TRANSACTION}",
            (upload_id, *key),
        ).rowcount
        if linked:
            imported += 1
        elif conn.execute(f"SELECT 1 FROM transactions WHERE {SAME_TRANSACTION}", key).fetchone():
            duplicates += 1  # already linked to an older file
        else:
            missing += 1  # in the file but not in the database

    conn.execute("UPDATE uploads SET rows_inserted = %s, rows_skipped = %s WHERE id = %s",
                 (imported, duplicates, upload_id))
    return {"imported": imported, "duplicates": duplicates, "missing": missing}


def backfill(folder: Path, save: bool = False) -> dict:
    """Returns {"files": [...], "unlinked": n}. Without `save`, every change is undone."""
    init_db()  # make sure the table has the latest columns
    files = []
    with get_db() as conn, conn.transaction(force_rollback=not save):
        user_id = get_owner_id(conn)
        for path in excel_files(folder):
            uploaded_at = datetime.fromtimestamp(path.stat().st_mtime, timezone.utc)
            result = {"name": path.name, "uploaded_at": uploaded_at}
            files.append(result)
            if conn.execute("SELECT 1 FROM uploads WHERE user_id = %s AND filename = %s AND uploaded_at = %s",
                            (user_id, path.name, uploaded_at)).fetchone():
                result["note"] = "already recorded, skipped"
                continue
            try:
                result.update(link_file(conn, user_id, path, uploaded_at))
            except ValueError as e:
                result["note"] = f"unreadable, skipped: {e}"
        unlinked = conn.execute(
            "SELECT COUNT(*) AS n FROM transactions WHERE user_id = %s AND upload_id IS NULL",
            (user_id,)).fetchone()["n"]
    return {"files": files, "unlinked": unlinked}


def find_duplicates(folder: Path) -> list[dict]:
    """Rows with the same date, beneficiary, note and amounts as an earlier row, per file. Reads only the files, not the database.

    Each duplicate is paired with the earlier row it matches. `overlap` is True when
    an older file has the same full narration, so both rows are the same payment.
    """
    seen = {}  # transaction key -> earlier rows with that key
    files = []
    for path in excel_files(folder):
        try:
            rows = parse_file(path)
        except ValueError:
            continue
        duplicates = []
        for r in rows:
            key = (r["date"], r["beneficiary"], r["txn_note"],
                   round(r["withdraw_amount"], 2), round(r["deposit_amount"], 2))
            row = {**r, "file": path.name, "text": " ".join(r["narration"].split())}
            earlier = seen.setdefault(key, [])
            if earlier:
                same = [e for e in earlier if e["file"] != path.name and e["text"] == row["text"]]
                duplicates.append({"row": row, "match": (same or earlier)[0], "overlap": bool(same)})
            earlier.append(row)
        files.append({"name": path.name, "rows": len(rows), "duplicates": duplicates})
    return files


def print_duplicates(files: list[dict]) -> None:
    for f in files:
        if not f["duplicates"]:
            continue
        print(f"\n{f['name']}: {len(f['duplicates'])} of {f['rows']} rows match an earlier row")
        if len(f["duplicates"]) == f["rows"] and all(d["overlap"] for d in f["duplicates"]):
            print("  Every row is also in an older file, so they are not listed.")
            continue
        for d in f["duplicates"]:
            row, match = d["row"], d["match"]
            amount = (f"paid {row['withdraw_amount']:,.2f}" if row["withdraw_amount"]
                      else f"received {row['deposit_amount']:,.2f}")
            if d["overlap"]:
                verdict = "same payment, the statements overlap"
            elif match["file"] == row["file"]:
                verdict = "LIKELY A SEPARATE PAYMENT, listed twice in this statement"
            else:
                verdict = "POSSIBLY A SEPARATE PAYMENT, the narrations differ"
            print(f"  {row['date']}  {amount}  -> {verdict}")
            print(f"    this row: {row['text']}")
            print(f"    matches:  {match['text']}  [{match['file']}]")


def print_report(report: dict, save: bool) -> None:
    print(f"{'Uploaded (UTC)':<17} {'Imported':>8} {'Duplicate':>9} {'Not in DB':>9}  File")
    for f in report["files"]:
        when = f"{f['uploaded_at']:%Y-%m-%d %H:%M}"
        if "note" in f:
            print(f"{when:<17} {'-':>8} {'-':>9} {'-':>9}  {f['name']} ({f['note']})")
        else:
            print(f"{when:<17} {f['imported']:>8} {f['duplicates']:>9} {f['missing']:>9}  {f['name']}")
    print(f"\nTransactions not linked to any file: {report['unlinked']}")
    print("Saved." if save else "Preview only, nothing was saved. Add --save to save this.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Rebuild upload history from kept Excel files.")
    parser.add_argument("folder", nargs="?", type=Path, default=BASE_DIR / "data" / "uploads")
    parser.add_argument("--save", action="store_true", help="save the result (default: preview only)")
    parser.add_argument("--show-duplicates", action="store_true",
                        help="only list rows that match an earlier row; saves nothing")
    args = parser.parse_args()
    if args.save and args.show_duplicates:
        parser.error("use --save and --show-duplicates separately")
    if not args.folder.is_dir():
        raise SystemExit(f"No folder at {args.folder}")
    if args.show_duplicates:
        print_duplicates(find_duplicates(args.folder))
        raise SystemExit
    try:
        print_report(backfill(args.folder, args.save), args.save)
    finally:
        close_pool()
