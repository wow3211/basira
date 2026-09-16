# Basira

Explainable AI (XAI) platform that helps beginner investors and students understand stock/ETF analysis by combining price data, financial ratios, and news sentiment into one dashboard with plain-language explanations — see `claude/basira_gp2_implementation_plan.md` in the project docs for the full build plan and rationale.

**Status:** backend Auth & User Management (UC07/08/09) and Data Source management (UC10) are implemented and tested. A branded frontend (landing page, login/register, dashboard shell, and a full admin panel for accounts + API keys) is built and verified end-to-end against the backend. Still to build: external data retrieval, ratio engine, sentiment classifier, XAI engine, search/dashboard, watchlist — see "What's next" below.

## Brand

Colors are extracted directly from the logo (`frontend/public/brand/basira-logo.jpg`):

- Navy `#212842` — primary background
- Cream `#E7D8C5` — text/accent

Defined once in `frontend/tailwind.config.js` (the `basira` palette) so every screen stays consistent with the logo automatically.

## Stack

- Backend: Python 3.11, FastAPI, SQLAlchemy 2.0, Alembic (migrations), JWT auth (python-jose + passlib/bcrypt).
- Frontend: React + Vite + Tailwind CSS + Framer Motion (animation) + React Router.
- Database: **Supabase** (hosted PostgreSQL) for anything beyond solo local dev — see `SUPABASE_SETUP.md`. SQLite works out of the box for quick local dev without any setup (default in `.env.example`).

## Running locally (no Docker, quickest for development)

**Backend:**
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

**Frontend** (separate terminal):
```bash
cd frontend
npm install
cp .env.example .env
npm run dev
```
Open http://localhost:5173.

Run the backend test suite:
```bash
cd backend && source .venv/bin/activate && pytest -v
```

## Switching the database to Supabase

See `SUPABASE_SETUP.md` for the full walkthrough (create a free project, get your connection string, never share it in chat). Once you have it, it's a one-line change: paste it as `DATABASE_URL` in `backend/.env`, then run `alembic upgrade head` again. No code changes — the app already speaks PostgreSQL via SQLAlchemy.

## Running with Docker Compose (Postgres, matches the intended production setup)

```bash
docker compose up --build
```
This starts Postgres, runs `alembic upgrade head` automatically, and serves the API on port 8000. (Use this or Supabase — you don't need both; Supabase is recommended so the database is reachable from anywhere, not just your machine.)

## What's implemented so far

**Backend:**
- `POST /api/auth/register`, `POST /api/auth/login` (JWT), `GET /api/auth/me`
- `POST/GET /api/admin/users`, `DELETE /api/admin/users/{id}` — UC07/UC09/UC08
- `POST/GET /api/admin/data-sources` — UC10 (keys never returned in responses)
- CORS configured (`FRONTEND_ORIGINS` in `.env`) so the React app can call the API

The full relational schema for all 16 domain classes (Asset/Stock/ETF, PriceRecord, FinancialStatement, NewsArticle, FinancialRatio, Evidence, InvestmentThesisCard, Watchlist/WatchlistItem, DataSource, User/Admin) is implemented in `backend/app/models/` and captured in the Alembic migration at `backend/alembic/versions/` — this is also the source for the report's ERD (Section 4.2): generate a diagram from `backend/app/models/` rather than drawing it by hand, so it never drifts from the real schema.

**Frontend:**
- Landing page with the brand identity and an animated hero (Framer Motion — entrance animation on the logo, scroll-triggered feature cards)
- Login / Register, wired to the real backend (tested end-to-end, not mocked)
- Dashboard shell (placeholder until search/analysis backend exists)
- Admin panel: add/list/delete user accounts (UC07-09) and add/list API keys & data sources (UC10) — this is the "manage accounts and app keys easily" screen, fully functional against the live backend

**Seeding the first admin:** there's no public way to create an admin account (by design — UC07's precondition is that only an admin can add users). Register a normal account, then promote it directly in the database:
```sql
UPDATE users SET role = 'admin' WHERE email = 'you@example.com';
```

## What's next (see the full implementation plan for detail)

1. External data clients (Alpha Vantage / Yahoo Finance) + retrieval pipeline — UC04.
2. Financial ratio engine (Debt-to-Equity, Current Ratio, risk labels).
3. News sentiment classifier (pretrained/lexicon-based, no training needed).
4. XAI explainability engine + Investment Thesis Card generation — UC03.
5. Search + Asset Dashboard UI/API — UC01, UC02, UC05.
6. Watchlist — UC06.
7. Testing (ratio accuracy, sentiment evaluation, end-to-end, usability) and deployment to a live URL.
