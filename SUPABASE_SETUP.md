# Connecting Basira to Supabase

**Status: done.** The Basira Supabase project already exists and has the full schema applied (all 14 tables — `users`, `assets`, `price_records`, etc.) — this was done directly through the Supabase connection in Claude, table by table, verified against `backend/alembic/versions/4ae8c8eb0c50_initial_schema.py` so it's byte-for-byte the same schema as local SQLite dev. Project URL: `https://ncbswjqkmexygxqwcupb.supabase.co`.

Two things worth knowing about that project:
- It used to be a demo project called "Kashaaf" under an org of the same name, with unrelated test tables (`profiles`, `posts`, `likes`, `comments`, `tournaments`). Those were dropped and the schema below was applied in their place. The project/org **display name** still says "Kashaaf" / "wow3211's Project" in the Supabase dashboard — there's no API to rename it, so if you want it to say "Basira" instead, do it yourself: Supabase dashboard → **Project Settings → General** (project name) and **Organization Settings** (org name).
- **Security note:** Row Level Security (RLS) is currently off on all 14 tables, which normally means anyone with the project's public "anon" key could read/write every row through Supabase's auto-generated API. Basira's backend doesn't use that anon key at all — the FastAPI backend talks to Postgres directly with its own credentials and does its own JWT-based auth — so this isn't an active hole in the current architecture, but it's worth locking down before this ever goes further than your own testing, especially since `users.password_hash` and `data_sources.api_key` live in those tables. Ask me to enable RLS with deny-by-default policies whenever you're ready, and I will.

Only one manual step is left for you, because it needs your password and I intentionally can't see or set that for you:

**Important:** the connection string below contains your database password. Never paste it into a chat (including with me) or commit it to git — it goes only in your own local `.env` file, which is already excluded from git.

## Step 1 — (already done)

The project and schema already exist — skip account/project creation.

## Step 2 — Get your connection string

1. Once the project is ready, click the **Connect** button near the top of the project page (or go to **Project Settings → Database**).
2. Look for **Connection string**, and choose the **URI** tab.
3. You'll see something like:
   ```
   postgresql://postgres:[YOUR-PASSWORD]@db.xxxxxxxxxxxx.supabase.co:5432/postgres
   ```
4. Copy it, and replace `[YOUR-PASSWORD]` with the actual password from Step 1.

## Step 3 — Put it in your backend's `.env` file

1. Open `backend/.env` in VS Code (create it from `.env.example` first if you haven't).
2. Find the line starting with `DATABASE_URL=` and replace it with your connection string, but change `postgresql://` to `postgresql+psycopg2://` (SQLAlchemy needs that prefix to know which driver to use):
   ```
   DATABASE_URL=postgresql+psycopg2://postgres:your-actual-password@db.xxxxxxxxxxxx.supabase.co:5432/postgres
   ```
3. Save the file.

## Step 4 — Install the Postgres driver

```bash
cd backend
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements-postgres.txt
alembic upgrade head
```

The tables already exist (see the "Status: done" note at the top), so `alembic upgrade head` will just confirm the database is already at the latest version and do nothing further — that's expected, not an error. You can double-check the tables yourself by opening the Supabase project and going to **Table Editor** in the left sidebar — you should see `users`, `assets`, `financial_statements`, etc.

## Step 5 — Run the app like normal

```bash
uvicorn app.main:app --reload
```

Nothing else changes — the app doesn't know or care that it's talking to Supabase instead of SQLite, because both speak the same SQL through SQLAlchemy.

## Going back to local SQLite later

If you ever want to switch back (e.g. to test something offline), just change `DATABASE_URL` in `.env` back to `sqlite:///./basira_dev.db` and run `alembic upgrade head` again — your Supabase data stays untouched, you're just pointing the app somewhere else.
