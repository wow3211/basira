# Basira

Explainable AI (XAI) platform that helps beginner investors and students understand stock/ETF analysis by combining price data, financial ratios, and news sentiment into one dashboard with plain-language explanations — see `claude/basira_gp2_implementation_plan.md` in the project docs for the full build plan and rationale.

**Status:** backend Auth & User Management module (UC07/UC08/UC09) and Data Source management (UC10) are implemented and tested. Everything else in the implementation plan (external data retrieval, ratio engine, sentiment classifier, XAI engine, dashboard, watchlist, frontend) is still to build — see "What's next" below.

## Stack

- Backend: Python 3.11, FastAPI, SQLAlchemy 2.0, Alembic (migrations), JWT auth (python-jose + passlib/bcrypt).
- Frontend: React (not yet scaffolded).
- Database: PostgreSQL in Docker Compose for real use; SQLite works out of the box for local dev without Docker (default in `.env.example`).

## Running locally (no Docker, quickest for development)

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # defaults to a local SQLite file, no setup needed
alembic upgrade head             # creates all tables
uvicorn app.main:app --reload
```

API docs (interactive): http://localhost:8000/docs

Run the test suite:

```bash
cd backend
source .venv/bin/activate
pytest -v
```

## Running with Docker Compose (Postgres, matches the intended production setup)

```bash
docker compose up --build
```

This starts Postgres, runs `alembic upgrade head` automatically, and serves the API on port 8000.

## What's implemented so far

- `POST /api/auth/register` — public self-registration (Beginner Investor / Student / etc.)
- `POST /api/auth/login` — returns a JWT bearer token
- `GET /api/auth/me` — current user's profile
- `POST /api/admin/users` — UC07 Add User (admin only)
- `GET /api/admin/users` — UC09 View All Users (admin only)
- `DELETE /api/admin/users/{id}` — UC08 Delete User (admin only)
- `POST /api/admin/data-sources` — UC10 Manage API Keys / Data Sources (admin only)
- `GET /api/admin/data-sources` — list configured providers (admin only, keys never returned)

The full relational schema for all 16 domain classes (Asset/Stock/ETF, PriceRecord, FinancialStatement, NewsArticle, FinancialRatio, Evidence, InvestmentThesisCard, Watchlist/WatchlistItem, DataSource, User/Admin) is implemented in `backend/app/models/` and captured in the Alembic migration at `backend/alembic/versions/` — this is also the source for the report's ERD (Section 4.2): generate a diagram from `backend/app/models/` rather than drawing it by hand, so it never drifts from the real schema.

**Seeding the first admin:** there's no public way to create an admin account (by design — see UC07's precondition that only an admin can add users). Register a normal account, then promote it directly in the database:

```sql
UPDATE users SET role = 'admin' WHERE email = 'you@example.com';
```

## What's next (see the full implementation plan for detail)

1. External data clients (Alpha Vantage / Yahoo Finance) + retrieval pipeline — UC04.
2. Financial ratio engine (Debt-to-Equity, Current Ratio, risk labels) — feeds Beginner Investor / Student requirements.
3. News sentiment classifier.
4. XAI explainability engine + Investment Thesis Card generation — UC03.
5. Search + Asset Dashboard API — UC01, UC02, UC05.
6. Watchlist — UC06.
7. React frontend (search, dashboard, thesis card, watchlist, admin panel), with Arabic/English toggle.
8. Testing (ratio accuracy, sentiment evaluation, end-to-end, usability) and deployment (Docker Compose to a live host).
