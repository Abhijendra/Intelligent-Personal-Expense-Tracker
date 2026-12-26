"""Rebuilding upload history from old Excel files."""
import os

import pytest

from app.db.db import get_db, insert_transactions, list_uploads
from app.services.excel_parser import parse_file
from scripts.backfill_uploads import backfill, find_duplicates, print_duplicates
from tests.conftest import make_statement_xlsx, owner_id

DINNER = ("2026-04-01", "UPI-ZOMATO@okaxis-dinner", 250.1, None)
SALARY = ("2026-04-02", "SALARY CREDIT", None, 5000.0)
LUNCH = ("2026-05-01", "UPI-ZOMATO@okaxis-lunch", 300.0, None)


@pytest.fixture
def folder(db, tmp_path):
    """Two overlapping statements whose transactions were imported without history."""
    # Names sort opposite to upload times, so the order must come from the times
    for name, rows, mtime in [("z_april.xlsx", [DINNER, SALARY], 1_775_100_000),
                              ("a_may.xlsx", [SALARY, LUNCH], 1_777_700_000)]:
        path = tmp_path / name
        path.write_bytes(make_statement_xlsx(rows))
        os.utime(path, (mtime, mtime))
        insert_transactions(owner_id(), parse_file(path))
    return tmp_path


def _links():
    with get_db() as conn:
        rows = conn.execute("SELECT t.txn_note, t.beneficiary, u.filename FROM transactions t "
                            "LEFT JOIN uploads u ON u.id = t.upload_id").fetchall()
    return {r["txn_note"] or r["beneficiary"]: r["filename"] for r in rows}


def test_preview_saves_nothing(folder):
    report = backfill(folder)
    assert [(f["name"], f["imported"], f["duplicates"], f["missing"]) for f in report["files"]] == [
        ("z_april.xlsx", 2, 0, 0), ("a_may.xlsx", 1, 1, 0)]
    assert report["unlinked"] == 0
    assert list_uploads(owner_id()) == []
    assert set(_links().values()) == {None}


def test_save_records_files_and_links_transactions(folder):
    backfill(folder, save=True)
    assert [(u["filename"], u["rows_inserted"], u["rows_skipped"]) for u in list_uploads(owner_id())] == [
        ("a_may.xlsx", 1, 1), ("z_april.xlsx", 2, 0)]
    expected = {"dinner": "z_april.xlsx", "SALARY CREDIT": "z_april.xlsx", "lunch": "a_may.xlsx"}
    assert _links() == expected

    # A second run changes nothing
    report = backfill(folder, save=True)
    assert all("already recorded" in f["note"] for f in report["files"])
    assert len(list_uploads(owner_id())) == 2
    assert _links() == expected


def test_reports_unreadable_files_and_missing_rows(folder):
    (folder / "bad.xlsx").write_bytes(b"not a workbook")
    (folder / "extra.xlsx").write_bytes(make_statement_xlsx([("2026-06-01", "NEVER IMPORTED", 1.0, None)]))
    files = {f["name"]: f for f in backfill(folder, save=True)["files"]}
    assert "unreadable" in files["bad.xlsx"]["note"]
    assert files["extra.xlsx"]["missing"] == 1
    assert "bad.xlsx" not in [u["filename"] for u in list_uploads(owner_id())]
    assert len(_links()) == 3  # no transactions were added


def test_find_duplicates_tells_overlaps_from_repeat_payments(tmp_path, capsys):
    def tea(ref):
        return ("2026-04-01", f"UPI-TEA SHOP@ybl-{ref}-UPI", 20.0, None)

    statements = {
        "1_old.xlsx": [tea(111), tea(222), SALARY],   # two real payments on one day
        "2_new.xlsx": [tea(222), tea(333), LUNCH],    # 222 overlaps, 333 is new
        "3_copy.xlsx": [SALARY, LUNCH],               # nothing new
    }
    for i, (name, rows) in enumerate(statements.items()):
        (tmp_path / name).write_bytes(make_statement_xlsx(rows))
        os.utime(tmp_path / name, (1000 + i, 1000 + i))

    files = find_duplicates(tmp_path)
    assert [[d["overlap"] for d in f["duplicates"]] for f in files] == [[False], [True, False], [True, True]]

    print_duplicates(files)
    out = capsys.readouterr().out
    assert out.count("LIKELY A SEPARATE PAYMENT") == 1
    assert out.count("POSSIBLY A SEPARATE PAYMENT") == 1
    assert out.count("statements overlap") == 1
    assert "UPI-TEA SHOP@ybl-222-UPI" in out
    assert "Every row is also in an older file" in out
