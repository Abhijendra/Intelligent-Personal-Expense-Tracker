# CLAUDE.md

This document provides guidance for Claude Code when working within this repository.

---

## Commands

```bash
# Run the app (port 5003)
source .venv/bin/activate && python -m app.main   # or: uvicorn app.main:app --port 5003 --reload

# Run all tests
source .venv/bin/activate && pytest

# Run a specific test file
source .venv/bin/activate && pytest tests/test_foo.py

# Install dependencies
pip install -r requirements.txt
```

> The application automatically initializes the SQLite database (`data/app.db`) on startup via `init_db()` in the FastAPI `lifespan` handler in `app/main.py`. `seed_db()` is currently commented out.

---

## Project Overview

**Spendly** is a FastAPI + SQLite personal expense tracker. Users upload bank statement Excel files to track and categorize spending.

### Core Workflow

1. User uploads a bank statement (`.xls` or `.xlsx`)
2. `excel_parser.py` parses the file into rows
3. Rows are inserted into the `transactions` table (duplicates skipped via `UNIQUE` constraint)
4. `categoriser.py` assigns categories using keyword matching, then LLM fallback

### Categorization Logic

1. **Primary**: keyword matching against `config/categories.json` (category → list of keywords)
2. **Fallback**: LLM via OpenAI API — uses `txn_note` + `beneficiary` to infer category
   - Returns `SKIP` for peer-to-peer transfers (e.g. "PAYMENT FROM PHONE" to a human name)
   - Includes retry logic if an invalid SKIP is returned
   - Inferred categories must already exist in `categories.json` (no new categories are added at runtime)

### Category Management

- Users can view and edit `categories.json` via the UI (not direct file exposure)
- Editing a category triggers re-categorization of all transactions via `/refresh-categories`

---

## Architecture

- **Python**: 3.12
- **Environment**: `.venv/`
- **Database**: SQLite at `data/app.db` (raw `sqlite3`, no ORM)
- **LLM**: OpenAI API (`OPENAI_API_KEY`, `OPENAI_MODEL` env vars via `.env`)

### File Structure

```
app/
  main.py                     # FastAPI app (`app`): lifespan, middleware, includes routers
  api/                        # route modules, one APIRouter each
    deps.py                   # login_required dependency, LoginRequired
    pages.py                  # /, /terms, /privacy
    auth.py                   # /login, /logout
    profile.py                # /profile
    transactions.py           # /upload, /refresh-categories, /category/add
  db/
    db.py                     # get_db, init_db, seed_db, insert_transactions, update_transaction_category
  services/
    excel_parser.py           # parse_file() — supports .xlsx (openpyxl) and .xls (xlrd)
    profile.py                # get_user_profile(), get_spending_report() — /profile queries
    users.py                  # register()
    categoriser.py            # categorise_transactions(), recategorise_all_transactions(), llm_categorise_transactions()
  core/config.py              # pydantic Settings: env vars, .env loading, DB/upload/categories paths
  core/web.py                 # templates, url_for, flash(), render(), redirect()
config/categories.json        # category → [keywords] mapping
templates/                    # stays at repo root; Flask pointed at it explicitly
  base.html                   # base layout with navbar and footer
  landing.html, login.html, profile.html, privacy.html, terms.html
static/
  css/style.css, css/landing.css
  js/main.js
data/
  app.db                      # SQLite database
  uploads/                    # uploaded Excel files
tests/
  conftest.py
  test_categoriser.py
```

### Request Flow

```
app/main.py → app/api/<router> → Route Handler → app/db/db.py → SQLite (data/app.db)
```

### Database Schema

**`users`**

| Column        | Type    |
|---------------|---------|
| id            | INTEGER PK AUTOINCREMENT |
| name          | TEXT    |
| email         | TEXT UNIQUE |
| password_hash | TEXT    |
| created_at    | TEXT    |

**`transactions`**

| Column         | Type    |
|----------------|---------|
| id             | INTEGER PK AUTOINCREMENT |
| date           | TEXT    |
| beneficiary    | TEXT    |
| txn_note       | TEXT    |
| withdraw_amount| REAL    |
| deposit_amount | REAL    |
| category       | TEXT    |
| category_source| TEXT    | `keyword` / `llm` / `manual`; NULL on old rows |
| upload_id      | INTEGER | Source `uploads.id`; NULL on rows imported before upload history existed |

**`uploads`** — one row per successfully imported statement

| Column        | Type    |
|---------------|---------|
| id            | INTEGER PK AUTOINCREMENT |
| filename      | TEXT    |
| stored_path   | TEXT    | saved as `data/uploads/<id>_<filename>` so re-uploads never overwrite |
| uploaded_at   | TEXT    |
| rows_inserted | INTEGER |
| rows_skipped  | INTEGER |

Duplicate detection: `UNIQUE(date, beneficiary, txn_note, withdraw_amount, deposit_amount)`

> Note: The column is `withdraw_amount` (not `withdrawal_amount` as in earlier docs).

---

## Routes

| Method | Path                  | Auth | Description                                  |
|--------|-----------------------|------|----------------------------------------------|
| GET    | `/`                   | No   | Landing page                                 |
| GET    | `/login`              | No   | Login form                                   |
| POST   | `/login`              | No   | Authenticate user                            |
| GET    | `/logout`             | Yes  | Clear session, redirect to landing           |
| GET    | `/profile`            | Yes  | Dashboard: stats, transactions, categories   |
| POST   | `/upload`             | Yes  | Upload `.xls`/`.xlsx`, parse, insert, categorize |
| POST   | `/refresh-categories` | Yes  | Re-run keyword categorization on all transactions |
| GET    | `/terms`              | No   | Terms of service                             |
| GET    | `/privacy`            | No   | Privacy policy                               |
| GET    | `/category/add`       | Yes  | Placeholder — not yet implemented            |

### Profile Page Features

- Summary stats: total spent, transaction count, top category
- Date range filter (`start_date`, `end_date` query params)
- Full transaction list (all matching transactions, newest first)
- Category breakdown with spend percentages; `Miscellaneous` always shown last
- "Uploaded Statements" table (filename, date, imported / duplicates skipped), newest first; unreadable uploads are not recorded

---

## Auth & Users

- `login_required` decorator redirects unauthenticated users to `/login`
- No public registration; users are created via the `register()` helper in `app/main.py`
- A hardcoded developer user (`abhijendra.work@outlook.com`) is registered on startup (silently ignored if already exists)
- Demo credentials (seeded when `users` table is empty — currently `seed_db()` is commented out):
  - **Email**: `demo@spendly.com`
  - **Password**: `demo123`

---

## Excel Parsing

`app/services/excel_parser.py` → `parse_file(path)` dispatches to:

- `_parse_xlsx()` — uses `openpyxl`
- `_parse_xls()` — uses `xlrd`

Both parsers:
- Locate the header row by scanning for a `"Date"` cell in column 1
- Parse `Narration` field: UPI narrations (`UPI-<beneficiary>@...-<note>`) are split into `beneficiary` + `txn_note`
- Skip rows with zero withdrawal and zero deposit
- Normalize dates to `YYYY-MM-DD`

---

## Code Style Guidelines

- Write modular and maintainable code
- Prioritize clarity and readability; keep the codebase beginner-friendly
- Use `pathlib` for all file system and path operations (not `os`)
- No ORM — use raw `sqlite3` throughout
- Routes are plain `def` (threadpool), not `async def`, because sqlite3/openpyxl/OpenAI calls block
- Templates all extend `templates/base.html`

---

## Dependencies

See `requirements.txt`:

- `fastapi`, `uvicorn`, `python-multipart`, `itsdangerous`, `jinja2` — web framework, server, form/upload parsing, signed sessions, templates
- `werkzeug` — password hashing only
- `openpyxl`, `xlrd>=2.0` — Excel parsing
- `openai` — LLM categorization fallback
- `pydantic-settings`, `python-dotenv` — settings and `.env` loading (`app/core/config.py`)
- `pytest`, `httpx` — testing (route tests in `tests/test_routes.py` use FastAPI's `TestClient`)

---

## Work in Progress

- `/category/add` returns a placeholder string — category add/edit UI is not yet implemented
