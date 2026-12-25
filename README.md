# StockPilot

Multi-warehouse inventory and purchasing. Append-only stock movements with a cached stock_levels table, purchase orders, JWT roles.

## What was fixed and improved

After the first version, the project went through a round of review, fixes and testing. The commit history shows each step.

**Security**

- The app refuses to start without a strong secret key. Keys and demo passwords come from `.env` instead of the source code.
- Login attempts are limited to 5 failures per 15 minutes for each address and email.
- Deactivated users can no longer sign in.
- Cross-origin access is limited to listed origins, methods and headers.

**Correctness**

- Retrying a purchase order receipt with the same idempotency key no longer counts the stock twice.

**Setup and packages**

- `run.sh` now also works on Windows (Git Bash).

**Testing**

- 23 automated backend tests pass, including new ones for these fixes.
- The app was started from a clean copy, then checked for page loading, login, rejected wrong passwords and API responses.
- GitHub Actions runs linting, tests, dependency audits and a secret scan on every push.

## Stack

- Backend: FastAPI + SQLAlchemy 2 + SQLite on `:8101`
- Frontend: Vite + React + TS on `:5201`

## Run

```bash
./run.sh
```

That creates `backend/.env` with a random secret key (first run), seeds the DB, starts the API, then the UI. Or do it by hand:

```bash
# API
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # then set STOCKPILOT_SECRET_KEY
PYTHONPATH=. python -m app.seed
PYTHONPATH=. uvicorn app.main:app --reload --port 8101

# UI (other terminal)
cd frontend
npm install
npm run dev
```

Demo users: `admin@`, `buyer@`, `ops@`, `viewer@stockpilot.local`. The seed step prints their shared password the first time it runs (or set `STOCKPILOT_DEMO_PASSWORD`).

## Tests

```bash
cd backend
source .venv/bin/activate
PYTHONPATH=. pytest -q
```

## Notes

- Movements take an `Idempotency-Key` header. Same key returns the original row instead of double-posting.
- Trying to drive stock negative returns **409** and leaves balances alone.
- Transfers post `transfer_out` immediately, then `transfer_in` on confirm.
- Sending a PO bumps `on_order`; receiving creates receipt movements and drains it.
- Row locking uses `SELECT ... FOR UPDATE`, which SQLite ignores. Run on PostgreSQL if you need concurrent writers.
- Failed logins are throttled per client address and email (5 per 15 minutes by default).
- Reorder page is a plain 4-week moving average — not fancy, just enough to spot lows.

## Development

```bash
make install   # Python dev tools and frontend dependencies
make check     # ruff, tests, bandit, pip-audit, frontend lint and build
```

CI runs the same checks on every push and pull request, plus a secret scan with gitleaks. To run the linters before each commit: `pip install pre-commit && pre-commit install`.

## About the code

This project was made with AI assistance. All fixing and code review was done by me ([BlackMirza01](https://github.com/BlackMirza01)).
