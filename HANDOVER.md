# Ollie — Handover & Setup Guide

Everything needed to run, deploy, and operate Ollie from scratch. **No credentials are
included** — you create your own database, secrets, and hosting accounts. Read
[`CLAUDE.md`](CLAUDE.md) for how the codebase is organised.

---

## 1. What you're receiving

- Full source: `backend/` (FastAPI API) and `frontend/` (Next.js app).
- Database schema as Alembic migrations (`backend/alembic/`) — no data.
- Documentation (this file + `CLAUDE.md` + `PRICING_EXPLAINED.md`).

**Not included** (you provide your own): the Postgres database + its data, all secrets
(`.env` files), and the hosting accounts (Railway/Vercel). You also need the **source data
CSVs** (sold records + for-sale listings) to populate the app — see §5.

---

## 2. Prerequisites

- Python **3.12**
- Node.js **18+** and npm
- A PostgreSQL database (local for dev, or a host like Railway / Neon / Supabase for prod)

---

## 3. Backend — local run

```bash
cd backend
python -m venv .venv
source .venv/Scripts/activate      # Windows Git Bash;  use .venv/bin/activate on macOS/Linux
pip install -r requirements.txt

cp .env.example .env               # then edit .env — see the env table in §7
alembic upgrade head               # builds the schema on your database
uvicorn app.main:app --reload      # API on http://localhost:8000  (docs at /docs)
```

On first boot an admin user is created from `SEED_ADMIN_EMAIL` / `SEED_ADMIN_PASSWORD`.

## 4. Frontend — local run

```bash
cd frontend
npm install
echo "NEXT_PUBLIC_API_BASE=http://localhost:8000" > .env.local
npm run dev                        # app on http://localhost:3000
```

Sign in with the seed admin credentials from §3.

---

## 5. Loading data

Two datasets, ingested newest-batch-wins. **Ingest sold first, then for-sale** (for-sale
valuation is built from the active sold batch).

- **Sold records** (comps) — realestate.co.nz scrape CSV.
- **For-sale listings** — Hougarden Auckland scrape CSV (the "v2" scrape carries floor area
  + last-sold).

Ingest either through the admin UI (**Admin → Upload**, sign in as admin) or programmatically
via `app.ingest.ingest_sold(...)` / `ingest_for_sale(...)`.

### Included sample data (`data/`)

This package ships with ready-to-upload Auckland data — see [`data/README.md`](data/README.md)
for full details. Upload it via **Admin → Upload** in this order:

1. `data/1_sold_comps/sold_comps.csv` → **Sold** (8,120 records, floor pre-filled ~92%) — once.
2. `data/2_forsale_week1/forsale_week1.csv` → **For-sale** (~14,589 listings, 2026-07-02) — week 1.
3. `data/3_forsale_week2/forsale_week2.csv` → **For-sale** (~14,556 listings, 2026-07-03) — week 2;
   demonstrates the weekly refresh (replaces active listings, updates history/trends).

After steps 1–2 the site is fully usable. Files are 100–140 MB — if a browser upload times out,
ingest programmatically (below) or raise the server's upload size limit. Thereafter, keep the
system current by running your own weekly scrape in the same column format and uploading it.

> ⚠️ **Sold floor-area caveat.** The sold CSV's `key_floor_area` column is empty (~0%). The
> production sold data carried ~99% floor area from a **separate enrichment step**, and the
> size-aware valuation depends on it. If you re-ingest the raw sold CSV by itself you will lose
> the floor coverage and the size cap. Options: (a) keep an enriched sold export that includes
> `floor_area_m2`/`key_floor_area`, or (b) merge floor back onto the CSV (match on address)
> before ingesting. Confirm floor coverage after any sold re-ingest.

After ingest, valuation columns are computed and stored. **If you change pricing code, you
must re-ingest for-sale** for existing rows to pick it up.

---

## 6. Deployment

The app auto-deploys from a Git repository. Backend and frontend can share one repo.

### Database
Create a PostgreSQL instance (Railway/Neon/etc.). **Co-locate it with the backend** to avoid
cross-network egress costs. Migrations run automatically on backend deploy (see start command).

### Backend → Railway (or any Python host)
- Config files already present: `railway.json`, `Procfile`, `nixpacks.toml`, `runtime.txt`.
- Start command: `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- Health check: `GET /health`
- Set the backend env vars from §7. Use the database's **internal** URL if the DB is in the
  same project (free networking).

### Frontend → Vercel (or any Next.js host)
- Root directory: `frontend/`
- Build: `next build` · Output: default (`.next`)
- Set `NEXT_PUBLIC_API_BASE` to the deployed backend URL.
- Add the frontend's URL to the backend's `CORS_ORIGINS`.

---

## 7. Environment variables

### Backend (`backend/.env`)
| Var | Required | Notes |
|---|---|---|
| `DATABASE_URL` | ✅ | Postgres URL. `postgresql://…` is auto-upgraded to psycopg v3. |
| `JWT_SECRET` | ✅ | Generate: `python -c "import secrets; print(secrets.token_urlsafe(64))"` |
| `JWT_ALGORITHM` | | Default `HS256` |
| `JWT_EXPIRY_MINUTES` | | Default `60` |
| `SEED_ADMIN_EMAIL` | | First admin, created on first boot |
| `SEED_ADMIN_PASSWORD` | | Change immediately after first login |
| `CORS_ORIGINS` | ✅ (prod) | Comma-separated allowed origins, e.g. your Vercel URL |

### Frontend (`frontend/.env.local`)
| Var | Required | Notes |
|---|---|---|
| `NEXT_PUBLIC_API_BASE` | ✅ | Backend base URL (e.g. `http://localhost:8000` or the prod URL) |

**Never commit `.env` / `.env.local`** — both are gitignored. Rotate any secret that is ever
shared.

---

## 8. Common tasks

| Task | How |
|---|---|
| Rebuild schema on a fresh DB | `cd backend && alembic upgrade head` |
| Create a new migration | `alembic revision --autogenerate -m "msg"` then review |
| Refresh listings | Ingest a new for-sale CSV (Admin → Upload) |
| Refresh comps | Ingest a new sold CSV (mind the floor caveat, §5) |
| Change a pricing rule | Edit `backend/app/pricing/pipeline.py`, then **re-ingest for-sale** |
| Reset admin password | Update the user row, or re-seed via env + fresh DB |

See [`CLAUDE.md`](CLAUDE.md) for the architecture and the valuation logic.
