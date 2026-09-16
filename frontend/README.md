# Basira — Frontend

React + Vite + Tailwind. Brand colors are pulled directly from the logo (`public/brand/basira-logo.jpg`) into `tailwind.config.js` under the `basira` color palette (`basira-navy`, `basira-cream`, etc.) — use those tokens rather than hardcoding hex values anywhere new.

## Running locally

```bash
npm install
cp .env.example .env     # points at your local backend by default
npm run dev
```

Open http://localhost:5173. The backend must be running separately (see `../backend/README.md`) at the URL set in `.env` (`VITE_API_BASE_URL`), and the backend's `FRONTEND_ORIGINS` must include `http://localhost:5173` (it does by default) or the browser will block requests with a CORS error.

## What's here

- `src/pages/Landing.jsx` — public marketing/home page.
- `src/pages/Login.jsx`, `Register.jsx` — auth screens.
- `src/pages/Dashboard.jsx` — placeholder authenticated home (search/analysis UI comes once the backend's ratio engine and XAI modules exist).
- `src/pages/Admin.jsx` — account management (UC07–UC09) and API key/data source management (UC10). This is the "manage app keys and accounts easily" screen.
- `src/context/AuthContext.jsx` — holds the logged-in user + JWT, exposes `login`/`register`/`logout`/`isAdmin` via `useAuth()`.
- `src/api/` — thin wrappers around each backend endpoint; add new files here as new backend modules ship (e.g. `api/assets.js` once search/dashboard exists).
- `src/components/Logo.jsx` — the animated wordmark used on the landing hero (set `animated={false}` anywhere it repeats, like the navbar, so the entrance animation doesn't replay on every navigation).

## Building for production

```bash
npm run build
```

Output goes to `dist/` — deploy that as a static site (Vercel/Netlify both work with zero config for a Vite app).
