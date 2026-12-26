# CLAUDE.md

This document provides guidance for Claude Code when working within this repository.

---

## Commands

```bash
# Run the app (port 5003)
(cd frontend && npm install && npm run build)      # build the React pages first
source .venv/bin/activate && python -m app.main   # or: uvicorn app.main:app --port 5003 --reload --reload-dir app

# Frontend development: keep the app running and, in a second terminal, open port 5173
cd frontend && npm run dev

# Frontend checks
cd frontend && npm run build && npm run lint && npm test

# Run all tests
source .venv/bin/activate && pytest

# Run a specific test file
source .venv/bin/activate && pytest tests/test_foo.py

# Install dependencies
pip install -r requirements.txt
```

> The application automatically creates any missing PostgreSQL tables on startup via `init_db()` in the FastAPI `lifespan` handler in `app/main.py`, and upgrades older ones (rows without an owner go to the `DEV_USER_EMAIL` account; startup stops with an error if that account doesn't exist). `seed_db()` is currently commented out.

---

## Project Overview

**Spendly** is a personal expense tracker with a FastAPI + PostgreSQL backend and a React + TypeScript frontend. Users upload bank statement Excel files to track and categorize spending.

### Core Workflow

1. User uploads a bank statement (`.xls` or `.xlsx`)
2. `excel_parser.py` parses the file into rows; the file is then deleted (never keep it, it is sensitive)
3. Rows are inserted into the `transactions` table (duplicates skipped via `UNIQUE` constraint)
4. `categoriser.py` assigns categories using keyword matching, then LLM fallback

### Categorization Logic

1. **Primary**: keyword matching against the user's own categories, in order (first match wins). Keywords of up to 3 letters only match whole words
2. **Fallback**: LLM via OpenAI API — uses `txn_note` + `beneficiary` to infer category
   - Returns `SKIP` for peer-to-peer transfers (e.g. "PAYMENT FROM PHONE" to a human name)
   - Includes retry logic if an invalid SKIP is returned
   - Inferred categories must already be in the user's list

### Category Management

- Each user has their own list in the `categories` table, edited on the Categories page
- `config/categories.json` is only the template copied to new users; keep personal keywords (names, phone numbers) out of it. Changing it doesn't affect existing users
- The whole list is saved at once (`PUT /api/categories`). Renaming or deleting a category also updates its transactions, then keyword matching runs again (no LLM calls)
- When sorting again, rows with source `keyword` that match nothing become uncategorised; `manual` rows never change
- Each category has a type, `spending` or `investment`. New lists start with only `investments` (or `investment`) as an investment
- The matching rule is written twice, `keyword_matches()` in `categoriser.py` and `lib/keywords.ts`: change both together

### Investments

- Payments in an investment category are not spending: `splitInvestments()` in `lib/insights.ts` (and `NOT_INVESTED` in `profile.py`) keeps them out of total spent, the chart, daily average, top payee and categories
- Money received has no category, but the user can mark a deposit as an investment coming back (Transactions page). It then counts as "returned" instead of "Money in". Never done automatically: keywords like "saving" also match interest

---

## Architecture

- **Python**: 3.12
- **Frontend**: React 19, Vite, TypeScript, built to `frontend/dist` and served by FastAPI
- **Environment**: `.venv/`
- **Database**: PostgreSQL via `DATABASE_URL` in `.env` (raw SQL with `psycopg` 3, no ORM)
- **LLM**: OpenAI API (`OPENAI_API_KEY`, `OPENAI_MODEL` env vars via `.env`)

### File Structure

```
app/
  main.py                     # FastAPI app (`app`): lifespan, middleware, includes routers under /api
  api/                        # route modules, one APIRouter each
    deps.py                   # login_required dependency (401 when signed out)
    schemas.py                # Pydantic models for the JSON; mirrored in frontend/src/api/types.ts
    auth.py                   # /api/signup, /api/login, /api/logout, /api/me
    categories.py             # /api/categories: checks and saves the user's list
    dashboard.py              # /api/dashboard
    transactions.py           # /api/upload, /api/refresh-categories, /api/transactions/{id}/category
    frontend.py               # serves frontend/dist for every non-API address
  db/
    db.py                     # get_db (connection pool), close_pool, init_db, seed_db, insert_transactions, update_transaction_category, list_categories, save_categories
  services/
    excel_parser.py           # parse_file() — supports .xlsx (openpyxl) and .xls (xlrd)
    profile.py                # get_user_profile(), get_spending_report() — dashboard queries
    users.py                  # register()
    categoriser.py            # categorise_transactions(), recategorise_all_transactions(), llm_categorise_transactions()
  core/config.py              # pydantic Settings: env vars, .env loading, DATABASE_URL, categories path
config/categories.json        # template for new users: category → [keywords]
frontend/                     # React 19 + Vite + TypeScript
  vite.config.ts              # dev server forwards /api to port 5003 (override with API_URL)
  src/
    App.tsx                   # page routes
    lib/                      # plain functions: dates.ts (periods), format.ts (₹, names), insights.ts (all dashboard figures), keywords.ts (keyword matching), tones.ts (category colours)
    api/client.ts, types.ts   # every backend call; response types
    context/                  # signed-in user (useAuth), toasts (useToast), loaded data (useShell)
    hooks/                    # useDashboard (loads data once), usePeriod (period in the URL), useCategoryDrafts, useCategoryEditor (unsaved changes), useTheme, useSidebar (left pane collapsed or not, Ctrl + B), useDismiss
    components/               # AppShell (sidebar / phone tab bar), AccountMenu, Brand, ProtectedRoute, SaveBar, PasswordInput, dashboard/*
    pages/                    # Landing, Login, Signup, Overview, Transactions, Categories, Statements, NotFound
    styles/                   # style.css (design tokens, shared parts), dashboard.css (signed-in pages), landing.css
    test/                     # Vitest + Testing Library
scripts/
  migrate_sqlite_to_postgres.py  # one-off copy of the old data/app.db
  backfill_uploads.py            # one-off: rebuild upload history from old Excel files (preview unless --save)
  import_categories.py           # replace one user's categories with a JSON file
tests/
  conftest.py                 # runs tests in a temporary PostgreSQL schema, dropped afterwards
  test_api.py, test_signup.py, test_routes.py, test_categoriser.py, test_migration.py, test_backfill.py, test_per_user.py, test_categories.py, test_investments.py
```

### Request Flow

```
React (frontend/src/api/client.ts) → app/main.py → app/api/<router> → app/db/db.py → PostgreSQL
```

### Database Schema

**`users`**

| Column        | Type    |
|---------------|---------|
| id            | INTEGER PK (identity) |
| name          | TEXT    |
| email         | TEXT UNIQUE |
| password_hash | TEXT    |
| created_at    | TIMESTAMPTZ |

**`transactions`**

| Column         | Type    |
|----------------|---------|
| id             | INTEGER PK (identity) |
| user_id        | INTEGER NOT NULL | Owner, references `users.id` |
| date           | TEXT    | `YYYY-MM-DD`; unrecognised formats are kept as-is |
| beneficiary    | TEXT    |
| txn_note       | TEXT    |
| withdraw_amount| NUMERIC(14,2) |
| deposit_amount | NUMERIC(14,2) |
| category       | TEXT    |
| category_source| TEXT    | `keyword` / `llm` / `manual`; NULL on old rows |
| upload_id      | INTEGER | References `uploads.id`; NULL on rows imported before upload history existed |
| occurrence     | INTEGER | 1, 2, 3... for identical rows within one statement |
| upi_ref        | TEXT    | 12-digit UPI reference; stored only, not sent to the frontend; NULL on old and non-UPI rows |

**`categories`** — each user's own list

| Column   | Type    |
|----------|---------|
| id       | INTEGER PK (identity) |
| user_id  | INTEGER NOT NULL, references `users.id` |
| name     | TEXT    | unique per user (checked at commit, so names can be swapped) |
| keywords | TEXT[]  |
| position | INTEGER | order in which categories are tried |
| type     | TEXT    | `spending` / `investment` |

**`uploads`** — one row per successfully imported statement

| Column        | Type    |
|---------------|---------|
| id            | INTEGER PK (identity) |
| user_id       | INTEGER NOT NULL, references `users.id` |
| filename      | TEXT    |
| stored_path   | TEXT    | only set on uploads made when files were still kept; NULL on new ones |
| uploaded_at   | TIMESTAMPTZ |
| rows_inserted | INTEGER |
| rows_skipped  | INTEGER |

Duplicate detection: `UNIQUE(user_id, date, beneficiary, txn_note, withdraw_amount, deposit_amount, occurrence)`. Payments are only compared with the same user's payments. `occurrence` keeps identical payments made on the same day; the parser assigns it per statement, so re-uploads are still skipped.

> Note: The column is `withdraw_amount` (not `withdrawal_amount` as in earlier docs).

---

## Routes

| Method | Path                              | Auth | Description                                  |
|--------|-----------------------------------|------|----------------------------------------------|
| POST   | `/api/signup`                     | No   | JSON `{name, email, password}`; creates the account and signs in (409 if the email is taken) |
| POST   | `/api/login`                      | No   | JSON `{email, password}`; sets the session cookie |
| POST   | `/api/logout`                     | No   | Clear session                                |
| GET    | `/api/me`                         | Yes  | Signed-in user                               |
| GET    | `/api/dashboard`                  | Yes  | Stats, transactions, categories, monthly totals, uploads |
| POST   | `/api/upload`                     | Yes  | Upload `.xls`/`.xlsx`, parse, insert, categorize |
| GET    | `/api/categories`                 | Yes  | The user's categories and keywords           |
| PUT    | `/api/categories`                 | Yes  | Save the whole list, then sort transactions again |
| POST   | `/api/refresh-categories`         | Yes  | Re-run categorization on the user's transactions |
| POST   | `/api/transactions/{id}/category` | Yes  | Set a category manually, or `__auto__` to reset (deposits: investment categories only) |
| GET    | anything else                     | No   | The React app (unknown `/api/*` gives 404)   |

Protected API routes return 401 when signed out. React pages: `/`, `/login`, `/signup`, and signed-in only: `/overview`, `/transactions`, `/categories`, `/statements` (`/profile` redirects to `/overview`).

### Signed-in Pages

- `/api/dashboard` is called once without dates; `lib/insights.ts` works out every figure in the browser, so changing the period is instant. The API still accepts `start_date` / `end_date`
- The period (`start_date`, `end_date`) lives in the URL and is kept when moving between pages
- **Overview**: total spent vs the previous period, bar chart (by day up to 45 days, else by month; clicking a bar drills down), money in, invested (and returned), average per month (per day when 45 days or less), top payee, the biggest categories with a "more" row for the rest (`Uncategorised` always shown), latest transactions
- **Transactions**: search, plus category and type filters (kept in the URL), grouped by day, category editing (choices stay unsaved in `useCategoryDrafts` until "Save changes"), "Update categories"
- **Categories**: add, rename, delete, reorder, set the type, edit keywords; unsaved until "Save changes" (`useCategoryEditor`)
- **Statements**: drag-and-drop upload and import history, newest first; unreadable uploads are not recorded

---

## Auth & Users

- `login_required` dependency returns 401; React then shows `/login`
- `login_required` returns the user's id. Every query on `transactions`, `uploads` or `categories` must filter by it (`user_id` is the first argument of these functions); another user's transaction gives 404
- Anyone can create an account at `/signup`. `register()` in `app/services/users.py` creates every user; it returns `None` if the email is taken
- Emails are saved in lower case and compared without regard to capitals. There is no email verification or password reset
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
- Parse `Narration` field: UPI narrations (`UPI-<beneficiary>@...-<note>`) are split into `beneficiary` + `txn_note`, and the 12-digit reference goes to `upi_ref`
- Number identical rows within a statement (`occurrence`)
- Skip rows with zero withdrawal and zero deposit
- Normalize dates to `YYYY-MM-DD`

---

## Code Style Guidelines

- Write modular and maintainable code
- Prioritize clarity and readability; keep the codebase beginner-friendly
- Use `pathlib` for all file system and path operations (not `os`)
- No ORM — use raw SQL with `psycopg` throughout: `with get_db() as conn:` (commits on success) and `%s` placeholders
- Routes are plain `def` (threadpool), not `async def`, because psycopg/openpyxl/OpenAI calls block
- Colours come from the tokens in `style.css`, written as `light-dark(light, dark)`; don't hardcode colours in components. Green is for buttons, menus and money in; the spending chart is indigo; category colours come from `lib/tones.ts`
- Frontend: small function components, no state library; all backend calls go through `api/client.ts`
- Change `app/api/schemas.py` and `frontend/src/api/types.ts` together

---

## Dependencies

See `requirements.txt`:

- `fastapi`, `uvicorn`, `python-multipart`, `itsdangerous` — web framework, server, upload parsing, signed sessions
- `werkzeug` — password hashing only
- `psycopg[binary,pool]` — PostgreSQL driver and connection pool
- `openpyxl`, `xlrd>=2.0` — Excel parsing
- `openai` — LLM categorization fallback
- `pydantic-settings`, `python-dotenv` — settings and `.env` loading (`app/core/config.py`)
- `pytest`, `httpx` — testing (API tests use FastAPI's `TestClient`)

Frontend: see `frontend/package.json` — `react-router`, `lucide-react` (icons), `@fontsource-variable/geist` (self-hosted font), `vitest` + Testing Library
