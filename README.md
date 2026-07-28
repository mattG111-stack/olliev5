# Ollie — Local Run Guide

Everything you need to boot the platform on your laptop. Two terminals, two commands.

---

## Architecture (one paragraph)

Two processes run side-by-side:

- **Backend** (`ollie/backend/`) — FastAPI + Python, talks to your Supabase Postgres database. Serves the JSON API on **port 8000**.
- **Frontend** (`ollie/frontend/`) — Next.js, serves the UI on **port 3000** and calls the backend at `http://localhost:8000`.

Stop both, and the app is off. Restart both, and you're back.

---

## Daily startup (the headline — 2 commands)

Open **two terminals** (cmd or PowerShell, either works).

### Terminal 1 — Backend

```cmd
cd "D:\scraping scripts\property site\ollie\backend"
.venv\Scripts\activate.bat
python -m uvicorn app.main:app --port 8000
```

Wait until you see `Application startup complete`. Leave running. Your prompt will show `(.venv)` once activated.

### Terminal 2 — Frontend

```cmd
cd "D:\scraping scripts\property site\ollie\frontend"
npm run dev
```

Wait until you see `Ready in 1.x s`. Leave running.

### Open the app

http://localhost:3000

Sign in with:

- **Email**: `admin@ollie.local`
- **Password**: `admin123`

To stop: hit `Ctrl+C` in each terminal.

---

## First-time setup (one-time per machine)

You've already done this on your current machine. Listed here for reference if you ever set up a new one.

### Prerequisites

- Python 3.13 (`python --version`)
- Node 22 (`node --version`)
- A Supabase project with the connection string in hand

### Backend

```cmd
cd ollie\backend
python -m venv .venv
.venv\Scripts\activate.bat
pip install -r requirements.txt
copy .env.example .env
:: Edit .env: paste your Supabase DATABASE_URL with the password URL-encoded
alembic upgrade head
```

### Frontend

```cmd
cd ollie\frontend
npm install
:: .env.local already exists, pointing to http://localhost:8000
```

---

## Where things live

| What | Path |
|---|---|
| Backend code | `ollie/backend/app/` |
| Backend config (secrets) | `ollie/backend/.env` |
| SQLAlchemy models | `ollie/backend/app/models.py` |
| API routers | `ollie/backend/app/routers/` |
| Pricing engine | `ollie/backend/app/pricing/` |
| CSV ingestion | `ollie/backend/app/ingest.py` |
| Frontend code | `ollie/frontend/app/` |
| Frontend config | `ollie/frontend/.env.local` |
| Shared API client | `ollie/frontend/lib/api.ts` |
| Sidebar shell | `ollie/frontend/components/AppShell.tsx` |
| Database | Supabase (Sydney) — managed in the Supabase web dashboard |

---

## Common things to check

### Backend won't start

- Check `ollie/backend/.env` exists and `DATABASE_URL` is set with the password **URL-encoded** (`,` → `%2C`, `@` → `%40`)
- Make sure no other process is on port 8000: `netstat -ano | findstr :8000`

### Frontend can't reach the API

- Backend is running on port 8000? Hit http://localhost:8000/health — should return `{"status":"ok"}`
- `ollie/frontend/.env.local` has `NEXT_PUBLIC_API_BASE=http://localhost:8000`
- CORS errors? `ollie/backend/.env` must have `CORS_ORIGINS=http://localhost:3000`

### "Could not validate credentials" / 401 errors

JWT expired. Sign in again. Tokens last 12 hours (`JWT_EXPIRY_MINUTES=720` in `.env`).

### Port already in use

Kill whatever owns the port:

```bash
# Backend (port 8000)
powershell -Command "Get-NetTCPConnection -LocalPort 8000 | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force }"

# Frontend (port 3000)
powershell -Command "Get-NetTCPConnection -LocalPort 3000 | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force }"
```

### Forgotten admin password

The seed admin is recreated on every backend startup if no admin exists. To force a reset:

1. Edit `ollie/backend/.env` → set `SEED_ADMIN_PASSWORD` to whatever you want
2. In Supabase Table Editor → `users` → delete the row with `email = admin@ollie.local`
3. Restart the backend → it'll recreate the admin with the new password

### Wiping all data (start over)

```cmd
cd ollie\backend
.venv\Scripts\activate.bat
alembic downgrade base
alembic upgrade head
```

Then re-upload your CSVs via `/admin/upload` in the UI.

---

## Uploading weekly data

Sign in as admin → sidebar → **Admin → Weekly upload** → drag the three CSVs in:

| Slot | CSV |
|---|---|
| For Sale | output from the for-sale scraper |
| Sold | output from the sold-records scraper |
| Rent | output from the rental scraper |

You can upload just one of the three at a time — the others stay on the previous batch.

Column-schema reference: see [docs/UPLOAD_SCHEMA.md](docs/UPLOAD_SCHEMA.md) for required columns. The existing scrapers already produce matching output.

---

## Quick links

- **Frontend**: http://localhost:3000
- **Backend API**: http://localhost:8000
- **API docs (Swagger)**: http://localhost:8000/docs
- **Supabase dashboard**: https://supabase.com/dashboard → project "Ollie Property"
