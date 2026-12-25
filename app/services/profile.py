"""Queries behind the /profile dashboard."""
from app.db.db import get_db


def get_user_profile(user_id: int) -> dict | None:
    conn = get_db()
    try:
        user_row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    finally:
        conn.close()
    if not user_row:
        return None
    return {
        "name":     user_row["name"],
        "email":    user_row["email"],
        "joined":   user_row["created_at"],
        "initials": "".join(w[0].upper() for w in user_row["name"].split() if w),
    }


def get_spending_report(start_date: str = "", end_date: str = "") -> dict:
    """Summary stats, transaction list and category breakdown for an optional date range."""
    conn = get_db()

    clauses, date_params = [], []
    if start_date:
        clauses.append("date >= ?")
        date_params.append(start_date)
    if end_date:
        clauses.append("date <= ?")
        date_params.append(end_date)
    date_filter = ("WHERE " + " AND ".join(clauses)) if clauses else ""
    cat_where = date_filter + (" AND " if date_filter else "WHERE ") + \
                "category != '' AND category IS NOT NULL"

    row = conn.execute(
        f"SELECT SUM(withdraw_amount) AS total, COUNT(*) AS cnt FROM transactions {date_filter}",
        date_params,
    ).fetchone()
    total_spent       = row["total"] or 0.0
    transaction_count = row["cnt"]   or 0

    top_row = conn.execute(
        f"SELECT category FROM transactions {cat_where} "
        "GROUP BY category ORDER BY SUM(withdraw_amount) DESC LIMIT 1",
        date_params,
    ).fetchone()
    top_category = top_row["category"] if top_row else "N/A"

    stats = {
        "total_spent":       f"₹{total_spent:,.2f}",
        "transaction_count": transaction_count,
        "top_category":      top_category,
    }

    txn_rows = conn.execute(
        f"SELECT id, date, beneficiary, txn_note, category, category_source, withdraw_amount "
        f"FROM transactions {date_filter} ORDER BY date DESC",
        date_params,
    ).fetchall()


    transactions = [
        {
            "id":            r["id"],
            "date":          r["date"],
            "beneficiary":   r["beneficiary"],
            "txn_note":      r["txn_note"],
            "category":      r["category"] or "Uncategorised",
            "is_editable":   r["withdraw_amount"] > 0,
            "is_manual":     r["category_source"] == "manual",
            "amount":        f"₹{r['withdraw_amount']:,.2f}",
        }
        for r in txn_rows
    ]

    misc_parts = list(clauses) + ["withdraw_amount > 0"]
    misc_where = "WHERE " + " AND ".join(misc_parts)

    cat_rows = conn.execute(
        f"SELECT COALESCE(category, 'Miscellaneous') AS category, "
        f"SUM(withdraw_amount) AS total "
        f"FROM transactions {misc_where} "
        "GROUP BY COALESCE(category, 'Miscellaneous')",
        date_params,
    ).fetchall()

    misc_row = next((r for r in cat_rows if r["category"] == "Miscellaneous"), None)
    regular  = sorted(
        [r for r in cat_rows if r["category"] != "Miscellaneous"],
        key=lambda r: r["total"], reverse=True,
    )
    ordered = regular + ([misc_row] if misc_row else [])

    overall = sum(r["total"] for r in ordered)
    categories = [
        {
            "name":    r["category"],
            "amount":  f"₹{r['total']:,.2f}",
            "value":   round(r["total"], 2),
            "pct":     int(r["total"] / overall * 100) if overall else 0,
            "is_misc": r["category"] == "Miscellaneous",
        }
        for r in ordered
    ]

    monthly_rows = conn.execute(
        f"SELECT substr(date, 1, 7) AS month, SUM(withdraw_amount) AS total "
        f"FROM transactions {misc_where} GROUP BY month ORDER BY month",
        date_params,
    ).fetchall()
    monthly = [{"month": r["month"], "value": round(r["total"], 2)} for r in monthly_rows]

    conn.close()
    return {"stats": stats, "transactions": transactions, "categories": categories,
            "monthly": monthly}
