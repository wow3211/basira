# Connecting Basira to Supabase

Supabase gives you a real PostgreSQL database hosted on the internet, for free, so your app doesn't depend on your laptop being on. Takes about 5 minutes.

**Important:** the connection string you get in Step 3 contains your database password. Never paste it into a chat (including with me) or commit it to git — it goes only in your own local `.env` file, which is already excluded from git.

## Step 1 — Create a free account and project

1. Go to https://supabase.com and click **Start your project**. Sign up (GitHub login is fastest).
2. Click **New project**.
3. Fill in:
   - **Name:** `basira` (or anything you like)
   - **Database Password:** click **Generate a password**, then click the copy icon and paste it somewhere safe temporarily (a notes app) — you'll need it in Step 3.
   - **Region:** pick the one closest to you (e.g. an EU or Asia region close to Saudi Arabia).
4. Click **Create new project**. Wait 1-2 minutes while it sets up.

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

## Step 4 — Install the Postgres driver and create the tables

```bash
cd backend
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements-postgres.txt
alembic upgrade head
```

If `alembic upgrade head` finishes with no red errors, your Supabase database now has all of Basira's tables. You can double-check by opening your Supabase project, going to **Table Editor** in the left sidebar — you should see `users`, `assets`, `financial_statements`, etc.

## Step 5 — Run the app like normal

```bash
uvicorn app.main:app --reload
```

Nothing else changes — the app doesn't know or care that it's talking to Supabase instead of SQLite, because both speak the same SQL through SQLAlchemy.

## Going back to local SQLite later

If you ever want to switch back (e.g. to test something offline), just change `DATABASE_URL` in `.env` back to `sqlite:///./basira_dev.db` and run `alembic upgrade head` again — your Supabase data stays untouched, you're just pointing the app somewhere else.
