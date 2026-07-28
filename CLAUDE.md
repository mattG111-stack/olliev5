# Ollie — Auckland Property Intelligence Platform

> **For Claude / new developers:** this is the authoritative, up-to-date guide to the
> codebase. Read this first. Some older docs (`OLLIE_V4_SPEC.md`, `ALGORITHM.md`,
> `HOW_I_WOULD_BUILD_VALUATION.md`) describe an **earlier hedonic design** and are kept for
> history — where they disagree with this file or the code, **the code wins**. For setup &
> deployment, see [`HANDOVER.md`](HANDOVER.md).

## What Ollie does

Ollie ingests Auckland property data (sold records + live for-sale listings), values every
listing with an **independent, sold-data-driven estimate**, and surfaces below-market
"deals" automatically across the whole market. It also computes buy price, cashflow,
subdivision potential, and an opportunity score per listing.

## Tech stack

| Layer | Tech |
|---|---|
| Backend | Python 3.12, FastAPI, SQLAlchemy 2, Alembic, Pandas/NumPy |
| Database | PostgreSQL (any host; deployed on Railway) |
| Frontend | Next.js 14 (App Router), React 18, TypeScript, Tailwind, Recharts |
| Auth | JWT (python-jose), bcrypt password hashing |
| Deploy | Backend → Railway (Nixpacks), Frontend → Vercel |

## Repository layout

```
ollie/
├── backend/                    FastAPI app
│   ├── app/
│   │   ├── main.py             App entry: CORS, routers, seed-admin on boot, /health
│   │   ├── config.py           Settings (env vars via pydantic-settings)
│   │   ├── db.py               Engine + SessionLocal; normalises DATABASE_URL to psycopg v3
│   │   ├── models.py           ORM: ImportBatch, PropertyForSale, PropertySold, User
│   │   ├── security.py         JWT issue/verify, password hashing, seed admin, require_admin
│   │   ├── ingest.py           ingest_sold() / ingest_for_sale() — CSV → pricing → DB
│   │   ├── routers/
│   │   │   ├── auth.py         sign-up / sign-in / admin user management
│   │   │   ├── properties.py   listing list + detail + /comparables + /history
│   │   │   ├── dashboards.py   aggregate views (today, underpriced, cashflow, etc.)
│   │   │   └── admin_upload.py CSV upload endpoints (sold + for-sale ingest)
│   │   └── pricing/            ← THE VALUATION ENGINE (see below)
│   ├── alembic/                11 migrations; `alembic upgrade head` builds the schema
│   ├── requirements.txt
│   ├── railway.json / Procfile / nixpacks.toml / runtime.txt   deploy config
│   └── .env.example            env var template (no secrets)
└── frontend/                   Next.js app
    ├── app/                    pages (App Router): properties, property/[id], underpriced,
    │                           cashflow, subdividable, today, trends, admin/*, sign-in/up
    ├── components/             AppShell, PropertiesTable, Sparkline, SuburbTrendChart
    └── lib/                    api.ts (typed API client), auth.tsx, format.ts, translations.ts
```

## The valuation engine (`backend/app/pricing/`)

This is the core of the product. **Current method = CV-ratio** (replaced an earlier hedonic
in July 2026). See [`PRICING_EXPLAINED.md`](PRICING_EXPLAINED.md) for the plain-English
version.

**Core formula:** `Ollie value = CV × (area's median sold sale-price ÷ CV ratio)`, i.e. a
property's council valuation multiplied by how much the area is *currently* selling at
relative to CV. Bare sections are valued as `land area × the suburb's sold $/m²`.

Files:
- **`pipeline.py`** — orchestrator. `run_pipeline(for_sale_df, sold_dataset)` computes every
  output column per listing. Holds the tunable constants and all the deal-signal guards.
- **`buyprice.py`** — `CompEngine`, built once per ingest from the active sold batch:
  - `cv_ratio_for(...)` — the sale/CV ratio via a **comp cascade** (tightest tier with ≥2
    comps → suburb/district/type/global median). **Title-segmented**: cross-lease / leasehold
    / unit-title are never blended with freehold (they sell below CV).
  - `floor_rate_for(...)` — median sold **$/m² of floor** by suburb→type→global.
  - `sold_price_cap(...)` — median same-bed sold price (fallback cap for attached dwellings).
- **`glm.py`** — legacy hedonic (`pred_v35`) kept for the "his tool vs ours" comparison, plus
  `canonical_type()` which normalises property-type strings (incl. Chinese Hougarden types).
- **`subdivision.py`** (dev potential), **`cashflow.py`** (rent/yield), **`scoring.py`**
  (opportunity score + `is_underpriced`), **`assumptions.py`**, **`zones.py`**,
  **`audit.py`** (post-ingest data-quality warnings).

### Key constants & guards (all in `pipeline.py`)

| Constant | Value | Purpose |
|---|---|---|
| `PREMIUM_THRESHOLD` | $5,000,000 | Above this, price off the listing — too few comps to model |
| `RATIO_CAP` | 1.10 | Never value more than 10% above CV (guards stale CVs) |
| `FLOOR_BUFFER` | 1.20 | Value ≤ floor × suburb $/m² × 1.20 (size-aware cap) |
| `LAST_SOLD_YEARS` / `LAST_SOLD_BUFFER` | 2.0 / 1.25 | A recent prior sale caps the value |
| `STALE_DAYS` | 90 | On market >90 days → drop the deal flag (keep the value) |
| `DEAL_ASKING_CV_FLOOR` | 0.80 | Asking < 0.80×CV = auction/bait lure → drop the deal flag |
| `NO_FLOOR_DEAL_MAX` | $2,500,000 | Expensive listing with no floor area → drop the deal flag |

**`fair_value`** is the displayed Ollie value; **`margin`** and **`is_underpriced`** are the
deal signal (suppressed by the guards above but the value still shows). Deal flags are also
de-duplicated per building so one complex can't flood the list.

## Data model & ingestion

Two `ImportBatch`-scoped tables; only the latest batch of each type is `is_active`.
- **`PropertySold`** — comps/training data (realestate.co.nz scrape).
- **`PropertyForSale`** — live listings (Hougarden scrape) + all computed valuation columns.

Ingest via the admin upload UI or `app.ingest.ingest_sold()` / `ingest_for_sale()`. The
for-sale pipeline builds the `CompEngine` from the **active sold batch**, so **ingest sold
first, then for-sale**.

Ready-to-upload sample data ships in **`data/`** (sold comps + two weekly for-sale batches) —
see [`data/README.md`](data/README.md) and [`HANDOVER.md`](HANDOVER.md) for the upload steps.

> ⚠️ **Sold floor-area trap:** the sold CSV has **0% floor area** in `key_floor_area`; the
> live DB sold data has **~99% floor** from a separate enrichment. The size-aware valuation
> depends on that floor. **Re-ingesting the sold CSV alone silently destroys the floor.** When
> refreshing sold data, preserve `floor_area_m2` (see `HANDOVER.md` → Data). For-sale (v2
> scrape) carries ~71% floor natively.

## Frontend notes

- `lib/api.ts` — single typed client + all response interfaces. Base URL from
  `NEXT_PUBLIC_API_BASE`.
- `lib/auth.tsx` — JWT stored client-side; admin-gated routes under `app/admin/`.
- `lib/translations.ts` — maps Hougarden's Chinese property-type labels to English for display.
- Property detail (`app/property/[id]/page.tsx`) shows the valuation, the comparable sold
  sales table (title-matched), price history, cashflow, and a third-party (Hougarden) estimate.

## Conventions & gotchas

- `DATABASE_URL` is read from the env var (overrides `.env`). `db.py` rewrites
  `postgresql://` → `postgresql+psycopg://` automatically.
- Alembic uses the same `DB_URL`; `alembic upgrade head` is idempotent and runs on deploy.
- Valuation columns are **computed at ingest and stored** — the API serves stored values, so
  changing pricing code requires a **re-ingest** to take effect on existing rows.
- Property types arrive in mixed English/Chinese; always normalise with `canonical_type()`.
- Sold-record `type_of_title` is a numeric code (`1`=Freehold, `2`=Leasehold, `3`=Cross-Lease,
  `4`=Unit Title); for-sale stores text. `_title_bucket()` canonicalises both.

## Doc index

| Doc | Status |
|---|---|
| `CLAUDE.md` (this file) | ✅ current |
| `HANDOVER.md` | ✅ current — setup & deploy |
| `PRICING_EXPLAINED.md` | ✅ current — valuation in plain English |
| `README.md` | ⚠️ partly stale (mentions Supabase; DB is now Railway/any Postgres) |
| `DEPLOY.md` | ⚠️ partly stale (Supabase-specific; see HANDOVER for current) |
| `OLLIE_V4_SPEC.md`, `ALGORITHM.md`, `HOW_I_WOULD_BUILD_VALUATION.md`, `OUTLIER_AUDIT.md` | 📜 historical design — pre CV-ratio |
