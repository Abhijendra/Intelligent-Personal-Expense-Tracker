# Spendly - An AI based personal expense tracker

A personal expense tracker built with FastAPI, PostgreSQL and React. Upload your bank statement and Spendly automatically categorizes your transactions — using keyword rules first, then an OpenAI LLM as a fallback.

---

## Features

- Upload bank statements in `.xls` or `.xlsx` format
- Automatic transaction categorization (keyword-based + LLM fallback)
- Duplicate upload detection — re-uploading the same file is safe
- Dashboard with spend summary, category breakdown, and full transaction history
- Date range filtering
- Category management UI with one-click re-categorization
- User can edit categories according to them on UI.

---

## Getting Started

**Prerequisites**: Python 3.12, Node.js 22, PostgreSQL, a virtual environment tool, and an OpenAI API key.

```bash
# Clone and set up
git clone <repo-url>
cd ai-expense-tracker
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Create a `.env` file in the project root:

```env
DATABASE_URL=postgresql://spendly_user:<password>@localhost:5433/spendly-db
OPENAI_API_KEY=sk-...
OPENAI_MODEL=gpt-4o-mini

# Optional
SECRET_KEY=change-me                 # Session key (set this outside local dev)
DEV_USER_NAME=Dev                    # Registered on startup if email and password are set
DEV_USER_EMAIL=you@example.com
DEV_USER_PASSWORD=...
```

All settings are defined in `app/core/config.py`. The database must already exist; the app creates its tables on startup.

Upgrading from the SQLite version? Copy your old data (`data/app.db`) once, before uploading anything new:

```bash
python -m scripts.migrate_sqlite_to_postgres
```

```bash
# Build the frontend, then run the app
(cd frontend && npm install && npm run build)
python -m app.main
```

Open [http://localhost:5003](http://localhost:5003) and log in with:

| Email | Password |
|-------|----------|
| `demo@spendly.com` | `demo123` |

---

## How It Works

### Upload Flow

```
Upload .xls / .xlsx
  → Parse narration into beneficiary + transaction note
  → Insert rows (duplicates silently skipped)
  → Keyword match against config/categories.json
  → LLM categorization for unmatched transactions
```

The Excel file is deleted as soon as it has been read. Only its transactions are kept.

### Categorization

1. **Keyword matching** — each category in `config/categories.json` has a list of keywords. If any keyword appears in the transaction note or beneficiary name, the category is assigned.
2. **LLM fallback** — uncategorized transactions are sent to OpenAI. Peer-to-peer transfers with transaction note "PAYMENT FROM PHONE" to a person's name or merchant are skipped automatically by LLM.

### Excel Format

The parser expects standard Indian bank statement columns:

| Column | Description |
|--------|-------------|
| `Date` | Transaction date |
| `Narration` | UPI narration or description |
| `Withdrawal Amt.` | Debit amount |
| `Deposit Amt.` | Credit amount |

UPI narrations (`UPI-<beneficiary>@...-<note>`) are automatically split into a beneficiary and a transaction note.

---

## Project Structure

```
├── app/
│   ├── main.py               # FastAPI app, startup
│   ├── api/                  # JSON routes under /api
│   ├── db/
│   │   └── db.py             # PostgreSQL helpers (no ORM)
│   └── services/
│       ├── excel_parser.py   # .xlsx and .xls parsing
│       └── categoriser.py    # keyword + LLM categorization
├── config/
│   └── categories.json       # category → [keywords] mapping
├── frontend/                 # React 19 + Vite + TypeScript
├── scripts/                  # one-off data scripts
└── tests/
```

---

## Running Tests

```bash
source .venv/bin/activate
pytest

cd frontend && npm test
```

The backend tests need PostgreSQL. They run in a temporary schema of the `DATABASE_URL` database (or `TEST_DATABASE_URL` if set) and never touch your real tables.

## Frontend Development

Keep the app running on port 5003 and start Vite in a second terminal. Changes appear instantly at [http://localhost:5173](http://localhost:5173).

```bash
cd frontend && npm run dev
```

---

## Tech Stack

| Layer | Technology |
|-------|------------|
| Web framework | FastAPI |
| Frontend | React 19, Vite, TypeScript, Chart.js |
| Database | PostgreSQL (raw SQL with `psycopg` 3) |
| Excel parsing | openpyxl, xlrd |
| LLM | OpenAI API |
| Auth | Werkzeug password hashing |
| Testing | pytest, Vitest |
