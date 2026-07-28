# Ollie: fixed frontend build

This folder is the full Ollie repo with the Railway build failures fixed.

## Step 1: extract this zip properly

Extract it to a real folder. Do not run anything from inside the zip preview.
Windows will happily "open" a zip and run a script from a temp location where
the rest of the files are missing.

## Step 2: push it to GitHub

**Windows:** right-click `push-to-github.ps1` and choose "Run with PowerShell".

**Mac or Linux:** `bash push-to-github.sh`

If your default branch is `master` rather than `main`, pass it:

    .\push-to-github.ps1 master
    bash push-to-github.sh master

The script clones the `ollie` repo into a temp folder, copies these files over
it, commits and pushes. Your existing history is preserved. Nothing local is
overwritten.

When it finishes it prints the top level of what is now on GitHub. **If
`frontend` appears in that list, Railway will find it.** If it does not, send
that output back.

## Step 3: point Railway at it

Service > Settings > Source:

| Setting | Value |
| --- | --- |
| Repository | `ollie` (not `ollie-v2`) |
| Branch | `main` (or `master`) |
| Root Directory | `frontend` |

Service > Variables:

| Variable | Value |
| --- | --- |
| `BACKEND_ORIGIN` | `${{ollie-backend.RAILWAY_PRIVATE_DOMAIN}}` |
| `NEXT_PUBLIC_API_BASE` | leave empty |

`NEXT_PUBLIC_API_BASE` empty is deliberate. The browser then calls `/api` on the
same origin and Next proxies it to the backend, so there is no CORS to set up.

Redeploy.

---

## What was actually wrong

Four separate problems, in the order they were hit:

**1. Railway built Python instead of Node.** There is no `package.json` at the
repo root, only `build_pricing_docx.py`, so the builder classified the whole
repo as Python and never ran `next build`. Fixed by setting Root Directory to
`frontend`.

**2. Blocked on a security gate.** `next@14.2.5` carries CVE-2025-55184 and
CVE-2025-67779, both HIGH. Fixed by moving to `14.2.35`.

**3. A vulnerable `postcss` hidden inside Next.** Next 14 pins `postcss@8.4.31`
as a nested dependency, so bumping the direct one did not reach it. Fixed with
an `overrides` block forcing `8.5.23` across the whole tree.

**4. Crash loop on startup.** The `/api` rewrite in `next.config.js` took
`BACKEND_ORIGIN` verbatim. Railway's `RAILWAY_PRIVATE_DOMAIN` resolves to a bare
hostname with no scheme, and Next rejects a rewrite destination lacking
`http://` or `https://`, throwing `Invalid rewrite found` and exiting. The
config now normalises the value, so bare host, `host:port`, full `http://` and
full `https://` all work.

## Files changed from the original

Only these. Everything else is byte-identical to what you had.

| File | Change |
| --- | --- |
| `frontend/package.json` | next `^14.2.35`, postcss `^8.5.23`, added `engines` and the postcss override |
| `frontend/package-lock.json` | regenerated to match |
| `frontend/next.config.js` | `/api` rewrite normalises `BACKEND_ORIGIN` |
| `frontend/.nvmrc` | new, pins Node 20.19.0 |

Verified on this exact tree: `npm ci` clean, both named CVEs cleared,
`next build` compiles all 24 routes, server boots on `$PORT`, and `/sign-in`,
`/properties` and `/today` all return HTTP 200.

## One risk not yet tested

`frontend/app/layout.tsx` fetches Space Grotesk from Google Fonts at build time.
Every build verification above stubbed that font out, because the test
environment blocks Google's domains. Your Railway builds have never reached the
compile step, so whether that fetch succeeds there is still unknown.

If the deploy now fails with `NextFontError: Failed to fetch Space Grotesk`,
that is the cause, and the fix is to self-host the font file rather than fetch
it at build time.

## Unrelated issues found while reading the repo

Not fixed, since none of them affect the build. Worth cleaning up.

1. `backend/tests/test_valuation_accuracy.py` hardcodes
   `/Users/matthewgrant/projects/ollie/data/1_sold_comps/sold_comps.csv`. On any
   other machine those 8 tests silently skip, so the guard against valuation
   drift is not actually running. 31 tests pass, 8 skip for this reason.
2. `CLAUDE.md` documents `FLOOR_BUFFER = 1.20`, but the code sets it to `None`.
   The code comment explains why and the decision looks right. The doc is stale.
3. `CLAUDE.md` says 11 migrations. There are 27.
4. `backend/validation_report.md` reports 11.11% median APE, which is the
   pre-CV-ratio hedonic, with nothing marking it as historical.
5. `README.md` says Python 3.13 while `HANDOVER.md`, `runtime.txt` and
   `nixpacks.toml` all say 3.12. Checked the pinned dependencies and they all
   have working 3.13 wheels or pure-Python fallbacks, so this is not breaking
   anything, but the docs should agree.
6. `.gitignore` has no `*.zip` entry. That is how archives ended up committed to
   `ollie-v2` instead of source. Worth adding.
7. Both `railway.json` files still specify `"builder": "NIXPACKS"`, but Railway
   now uses railpack. The field is being ignored.
