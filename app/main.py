import sqlite3
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, File, Form, Request, UploadFile
from fastapi.responses import PlainTextResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from jinja2 import pass_context
from starlette.middleware.sessions import SessionMiddleware
from werkzeug.security import generate_password_hash, check_password_hash

from app.core.config import settings, BASE_DIR
from app.db.db import get_db, init_db, seed_db, create_user, get_user_by_email, insert_transactions
from app.services.excel_parser import parse_file
from app.services.categoriser import categorise_transactions, recategorise_all_transactions

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(name)s] %(levelname)s: %(message)s")
logger = logging.getLogger("root")

UPLOAD_DIR = settings.UPLOAD_DIR


def register(name, email, password):
    try:
        user_id = create_user(name, email, generate_password_hash(password))
    except sqlite3.IntegrityError:
        return "An account with that email already exists."
    return f"success: {user_id} created"


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    # seed_db()
    if settings.DEV_USER_EMAIL and settings.DEV_USER_PASSWORD:
        register(
            settings.DEV_USER_NAME or "Dev",
            settings.DEV_USER_EMAIL,
            settings.DEV_USER_PASSWORD.get_secret_value(),
        )
    yield


app = FastAPI(title=settings.PROJECT_NAME, lifespan=lifespan)
app.add_middleware(SessionMiddleware, secret_key=settings.SECRET_KEY.get_secret_value())
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")


# ------------------------------------------------------------------ #
# Templates, flash messages and auth helpers                          #
# ------------------------------------------------------------------ #
templates = Jinja2Templates(directory=BASE_DIR / "templates")


@pass_context
def url_for(context, name: str, **params) -> str:
    """Flask-style url_for for templates: url_for('static', filename='css/x.css')."""
    if "filename" in params:
        params["path"] = params.pop("filename")
    return context["request"].app.url_path_for(name, **params)


templates.env.globals["url_for"] = url_for


def flash(request: Request, message: str, category: str = "info") -> None:
    request.session.setdefault("_flashes", []).append([category, message])


def render(request: Request, template: str, **context):
    """Render a template with the session and any pending flash messages."""
    context["session"] = request.session
    context["flashes"] = request.session.pop("_flashes", [])
    return templates.TemplateResponse(request, template, context)


def redirect(route_name: str) -> RedirectResponse:
    # 303 so the browser always follows with GET (also after a POST)
    return RedirectResponse(app.url_path_for(route_name), status_code=303)


class LoginRequired(Exception):
    pass


@app.exception_handler(LoginRequired)
def login_required_handler(request: Request, exc: LoginRequired):
    return redirect("login")


def login_required(request: Request) -> int:
    user_id = request.session.get("user_id")
    if not user_id:
        raise LoginRequired()
    return user_id


# ------------------------------------------------------------------ #
# Routes                                                              #
# ------------------------------------------------------------------ #
# Routes are plain `def` (not async): FastAPI runs them in a threadpool,
# which is what we want because sqlite3, openpyxl and OpenAI calls block.

@app.get("/", name="landing")
def landing(request: Request):
    return render(request, "landing.html")


@app.get("/terms", name="terms")
def terms(request: Request):
    return render(request, "terms.html")


@app.get("/privacy", name="privacy")
def privacy(request: Request):
    return render(request, "privacy.html")


@app.get("/login", name="login")
def login_form(request: Request):
    if request.session.get("user_id"):
        return redirect("profile")
    return render(request, "login.html")


@app.post("/login")
def login(request: Request, email: str = Form(""), password: str = Form("")):
    if request.session.get("user_id"):
        return redirect("profile")
    user = get_user_by_email(email)
    if user is None or not check_password_hash(user["password_hash"], password):
        return render(request, "login.html", error="Invalid email or password.")
    request.session["user_id"] = user["id"]
    request.session["user_name"] = user["name"]
    return redirect("profile")


@app.get("/logout", name="logout")
def logout(request: Request):
    request.session.clear()
    return redirect("landing")


@app.get("/profile", name="profile")
def profile(request: Request, user_id: int = Depends(login_required),
            start_date: str = "", end_date: str = ""):
    conn = get_db()

    user_row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    if not user_row:
        conn.close()
        request.session.clear()
        return redirect("login")

    user = {
        "name":     user_row["name"],
        "email":    user_row["email"],
        "joined":   user_row["created_at"],
        "initials": "".join(w[0].upper() for w in user_row["name"].split() if w),
    }


    start_date = start_date.strip()
    end_date   = end_date.strip()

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
        f"SELECT date, txn_note, category, withdraw_amount "
        f"FROM transactions {date_filter} ORDER BY date DESC",
        date_params,
    ).fetchall()


    transactions = [
        {
            "date":        r["date"],
            "txn_note":    r["txn_note"],
            "category":    r["category"] or "Uncategorised",
            "amount":      f"₹{r['withdraw_amount']:,.2f}",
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
            "pct":     int(r["total"] / overall * 100) if overall else 0,
            "is_misc": r["category"] == "Miscellaneous",
        }
        for r in ordered
    ]

    conn.close()
    return render(request, "profile.html", user=user, stats=stats,
                  transactions=transactions, categories=categories,
                  start_date=start_date, end_date=end_date)


@app.post("/upload", name="upload")
def upload(request: Request, _: int = Depends(login_required),
           statement: UploadFile | None = File(None)):
    # Path(...).name drops any directory parts a client may send in the filename
    filename = Path(statement.filename).name if statement and statement.filename else ""
    suffix = Path(filename).suffix.lower()
    if suffix not in (".xls", ".xlsx"):
        flash(request, "Please upload a valid Excel file (.xls or .xlsx).", "error")
        return redirect("profile")
    dest = UPLOAD_DIR / filename
    with open(dest, "wb") as out:
        out.write(statement.file.read())
    try:
        rows = parse_file(dest)
    except ValueError as e:
        flash(request, str(e), "error")
        return redirect("profile")
    result = insert_transactions(rows)
    categorise_transactions(result["ids"])
    if result["skipped"]:
        flash(request, f"{result['inserted']} transactions imported. {result['skipped']} duplicates skipped.", "success")
    else:
        flash(request, f"{result['inserted']} transactions imported successfully.", "success")
    return redirect("profile")


@app.post("/refresh-categories", name="refresh_categories")
def refresh_categories(_: int = Depends(login_required)):
    updated = recategorise_all_transactions()
    return {"status": "ok", "updated": updated}


@app.get("/category/add", name="add_item_in_category", response_class=PlainTextResponse)
def add_item_in_category(_: int = Depends(login_required)):
    return "Add item"


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", port=5003, reload=True)
