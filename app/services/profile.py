"""Queries behind the /profile dashboard."""
from app.db.db import get_db


def get_user_profile(user_id: int) -> dict | None:
    with get_db() as conn:
        user_row = conn.execute("SELECT * FROM users WHERE id = %s", (user_id,)).fetchone()
    if not user_row:
        return None
    return {
        "name":     user_row["name"],
        "email":    user_row["email"],
        "joined":   user_row["created_at"],
        "initials": "".join(w[0].upper() for w in user_row["name"].split() if w),
    }


# Investments leave the account but are still the user's money, so they are not spending
NOT_INVESTED = """NOT EXISTS (
    SELECT 1 FROM categories AS c
    WHERE c.user_id = transactions.user_id AND c.name = transactions.category AND c.type = 'investment')"""


def get_spending_report(user_id: int, start_date: str = "", end_date: str = "") -> dict:
    """One user's stats, transactions and category breakdown for an optional date range."""
    clauses, params = ["user_id = %s"], [user_id]
    if start_date:
        clauses.append("date >= %s")
        params.append(start_date)
    if end_date:
        clauses.append("date <= %s")
        params.append(end_date)
    where = "WHERE " + " AND ".join(clauses)
    cat_where = "WHERE " + " AND ".join(clauses + ["category != ''", "category IS NOT NULL", NOT_INVESTED])
    misc_where = "WHERE " + " AND ".join(clauses + ["withdraw_amount > 0", NOT_INVESTED])

    with get_db() as conn:
        row = conn.execute(
            f"SELECT SUM(withdraw_amount) FILTER (WHERE {NOT_INVESTED}) AS total, COUNT(*) AS cnt "
            f"FROM transactions {where}",
            params,
        ).fetchone()

        top_row = conn.execute(
            f"SELECT category FROM transactions {cat_where} "
            "GROUP BY category ORDER BY SUM(withdraw_amount) DESC, category LIMIT 1",
            params,
        ).fetchone()

        # id breaks ties: without it Postgres may reorder same-day rows after an update
        txn_rows = conn.execute(
            f"SELECT id, date, beneficiary, txn_note, category, category_source, withdraw_amount, deposit_amount "
            f"FROM transactions {where} ORDER BY date DESC, id",
            params,
        ).fetchall()

        cat_rows = conn.execute(
            f"SELECT COALESCE(category, 'Miscellaneous') AS name, "
            f"SUM(withdraw_amount) AS total "
            f"FROM transactions {misc_where} GROUP BY name ORDER BY total DESC, name",
            params,
        ).fetchall()

        monthly_rows = conn.execute(
            f"SELECT substr(date, 1, 7) AS month, SUM(withdraw_amount) AS total "
            f"FROM transactions {misc_where} GROUP BY month ORDER BY month",
            params,
        ).fetchall()

    stats = {
        "total_spent":       f"₹{row['total'] or 0:,.2f}",
        "transaction_count": row["cnt"],
        "top_category":      top_row["category"] if top_row else "N/A",
    }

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
            "withdrawn":     float(r["withdraw_amount"]),
            "deposited":     float(r["deposit_amount"]),
        }
        for r in txn_rows
    ]

    # Miscellaneous always goes last
    regular = [r for r in cat_rows if r["name"] != "Miscellaneous"]
    misc    = [r for r in cat_rows if r["name"] == "Miscellaneous"]
    ordered = regular + misc

    # Amounts arrive as Decimal; the API sends plain numbers
    overall = sum(r["total"] for r in ordered)
    categories = [
        {
            "name":    r["name"],
            "amount":  f"₹{r['total']:,.2f}",
            "value":   float(r["total"]),
            "pct":     int(r["total"] / overall * 100) if overall else 0,
            "is_misc": r["name"] == "Miscellaneous",
        }
        for r in ordered
    ]

    monthly = [{"month": r["month"], "value": float(r["total"])} for r in monthly_rows]

    return {"stats": stats, "transactions": transactions, "categories": categories,
            "monthly": monthly}
