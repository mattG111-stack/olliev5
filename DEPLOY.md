# Ollie — Deployment Guide

Get the site live on a public URL the client can demo from. Three free services:

| Service | What it hosts | Cost |
|---|---|---|
| **GitHub** | Your code (private repo) | Free |
| **Railway** | FastAPI backend | Free $5/mo credit, then $5/mo |
| **Vercel** | Next.js frontend | Free Hobby plan, indefinite |
| **Supabase** | Postgres database | Already set up, free tier |

Total: ~30 minutes setup. ~$0 first month, ~$5/mo after.

---

## Step 0 — Prerequisites

You need accounts on all three. Sign up if you don't have them:

- https://github.com (use the same email you use for Supabase)
- https://railway.app (sign up with GitHub — easiest)
- https://vercel.com (sign up with GitHub — easiest)

---

## Step 1 — Push code to GitHub

### 1a. Create the repo

1. Go to https://github.com/new
2. Repository name: `ollie-property` (or whatever)
3. **Visibility: Private** (your code includes pricing logic — don't make this public)
4. Don't initialize with README / .gitignore / license
5. Click "Create repository"

GitHub shows you a URL like `https://github.com/yourname/ollie-property.git` — copy that.

### 1b. Push from your machine

Open a terminal at `D:\scraping scripts\property site\ollie\` and run:

```cmd
cd "D:\scraping scripts\property site\ollie"
git init
git branch -m main
git add .
git commit -m "Initial deployment"
git remote add origin https://github.com/YOURNAME/ollie-property.git
git push -u origin main
```

Wait until the push completes. Refresh GitHub — you should see your `backend/`, `frontend/`, `README.md`, etc.

⚠ If git asks for credentials, use a Personal Access Token (Settings → Developer Settings → Personal Access Tokens → "Generate new token (classic)" → tick `repo` scope → copy and paste when git asks for password).

---

## Step 2 — Deploy backend to Railway

### 2a. Create the project

1. Go to https://railway.app/new
2. Click **"Deploy from GitHub repo"**
3. Authorize Railway to access your GitHub if asked
4. Pick your `ollie-property` repo
5. Railway shows "Deploying…" — let it.

### 2b. Configure the root directory

Railway by default looks at the repo root. Our backend lives in `backend/`:

1. Click on the deployed service (the box that appeared)
2. Go to **Settings** tab → **Source** section
3. Set **"Root Directory"** to `backend`
4. Save. Railway will re-deploy from `backend/`.

### 2c. Add environment variables

Still in the service, go to **Variables** tab. Click **"New Variable"** and add each of these (you can paste them from your local `.env` file at `ollie\backend\.env`):

| Name | Value |
|---|---|
| `DATABASE_URL` | (paste from your local `.env`) |
| `JWT_SECRET` | (paste from your local `.env`) |
| `JWT_ALGORITHM` | `HS256` |
| `JWT_EXPIRY_MINUTES` | `720` |
| `SEED_ADMIN_EMAIL` | `admin@ollie.local` |
| `SEED_ADMIN_PASSWORD` | (pick a strong password — don't reuse the local one) |
| `CORS_ORIGINS` | leave blank for now — we'll set this after the frontend is deployed |

Click **Deploy** at the top to apply.

### 2d. Get the public URL

1. Go to **Settings** tab → **Networking** section
2. Click **"Generate Domain"** under Public Networking
3. Railway gives you a URL like `https://ollie-property-production.up.railway.app`
4. **Copy this URL** — the frontend needs it

### 2e. Verify backend is live

Open in your browser: `https://your-railway-url.up.railway.app/health`

You should see `{"status":"ok"}`. If it's spinning or 503, check the **Logs** tab for errors — most common is a typo in `DATABASE_URL` (special chars need to be URL-encoded, see the `.env` we made locally).

---

## Step 3 — Deploy frontend to Vercel

### 3a. Import the project

1. Go to https://vercel.com/new
2. Click **"Import Git Repository"** → pick your `ollie-property` repo
3. Vercel shows the import screen

### 3b. Configure

Set these on the import screen:

| Field | Value |
|---|---|
| Framework Preset | Next.js (should auto-detect) |
| Root Directory | `frontend` (click "Edit" next to the field) |
| Build Command | leave default (`next build`) |
| Output Directory | leave default |
| Install Command | leave default (`npm install`) |

Under **Environment Variables**, add:

| Name | Value |
|---|---|
| `NEXT_PUBLIC_API_BASE` | (paste your Railway URL from step 2d) |

Click **Deploy**. Wait ~2 minutes.

### 3c. Get the public URL

Vercel shows it on the "Deployment" page when done. Something like `https://ollie-property.vercel.app`.

**Copy this URL** — the backend needs it for CORS.

---

## Step 4 — Wire backend's CORS to the frontend

1. Back in Railway, open your backend service → **Variables** tab
2. Edit `CORS_ORIGINS`. Set it to:
   ```
   https://your-frontend-url.vercel.app
   ```
   (Paste the exact Vercel URL — no trailing slash. If you have multiple URLs, separate with commas.)
3. Click **Deploy** — Railway redeploys automatically.

---

## Step 5 — First-time test

1. Open `https://your-frontend-url.vercel.app`
2. Click "Sign in"
3. Use the admin credentials you set in Railway (`admin@ollie.local` / whatever you put as `SEED_ADMIN_PASSWORD`)
4. You should land on the Today's brief page, with **all the same data** that's in your local Supabase (because it IS the same database)

If sign-in fails with "Failed to fetch":
- CORS is misconfigured — check the value in Railway matches your Vercel URL exactly
- The seed admin doesn't exist — Railway didn't run lifespan startup, redeploy

---

## Send it to the client

Just send them:

- **URL**: `https://your-frontend-url.vercel.app`
- **Email**: `admin@ollie.local` (or create a user-role account for them via the admin panel)
- **Password**: whatever you set

**Better practice**: don't give them the admin password. In the admin panel:
1. Have them request access via `/sign-up`
2. Approve them at `/admin/pending`
3. They get user-role access, can't touch admin pages

---

## Optional — custom domain

When the client wants a real domain (`ollie.co.nz` etc.):

1. Buy domain anywhere (Namecheap, GoDaddy, etc.)
2. In Vercel → project Settings → Domains → add the domain
3. Vercel tells you what DNS records to add at your domain registrar
4. Wait ~10 min for DNS propagation, you're live

---

## Things that will trip you up

| Symptom | Fix |
|---|---|
| Backend "Application error" on Railway | Check Logs tab for the Python traceback. Usually a missing env var |
| Frontend signin works, but pages show "Failed to fetch" | `CORS_ORIGINS` doesn't match Vercel URL. Check trailing slash, http vs https |
| Backend works locally but fails on Railway | Different Python version. We pinned 3.13 in `runtime.txt` — keep that file |
| CSV upload from Vercel fails | The 50MB Vercel request body limit kicks in. Use CLI ingest for big files |
| Charts don't render on Vercel | Hard refresh (Ctrl+F5). Vercel sometimes serves a stale bundle on first deploy |
| Site is suddenly slow | Railway free tier hibernates after inactivity. First request after sleep wakes it (~10s). Upgrade to $5/mo plan if it bothers the client |

---

## What lives where after deployment

```
┌─────────────────────────────────────────────────────────────────┐
│                                                                  │
│  Client's browser  ──HTTPS──>  ollie-xxx.vercel.app             │
│                                (Next.js, static + serverless)   │
│                                       │                          │
│                                       │ HTTPS API calls          │
│                                       ▼                          │
│                          ollie-xxx.up.railway.app               │
│                          (FastAPI backend, always-on)           │
│                                       │                          │
│                                       │ PostgreSQL              │
│                                       ▼                          │
│                          aws-1-ap-southeast-2.supabase.com      │
│                          (Postgres, your existing DB)           │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

Same database in dev and prod — your local uvicorn and the deployed Railway one talk to the same Supabase. So data uploaded locally appears live too. Useful while iterating; **switch to a separate prod Supabase project later** if you want them isolated.
