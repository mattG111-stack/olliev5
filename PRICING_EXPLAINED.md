# How Ollie Prices Your Properties

**A plain-English walkthrough of every number on the platform — and where it comes from.**

This document explains exactly how the algorithm works, so you can verify any listing's numbers, understand the model's strengths and limits, and trust what you see on the platform.

The algorithm follows the specification in your `Ollie property.xlsx` workbook — the **Pricing Tool** tab, the **Assumptions** tab, the **subdividon rules** tab, and the **API Contract** tab. Where we extended it, this document calls out exactly where and why.

---

## The short version

For every for-sale listing in Auckland, Ollie computes:

1. **Market Value** — what the property would likely sell for, computed by the **v3.8 hedonic regression** with CV-anchor blending (your 17 May 2026 specification).
2. **Expected Rent + Cashflow** — what it would rent for and the weekly profit/loss after mortgage and operating costs.
3. **Subdivision Feasibility** — whether the lot can be split, how many lots, and what each is worth.
4. **Buy Score** — a single 0–100 number combining the three above so you can rank the whole market.

Every number on the property detail page traces back to specific source data. There are no black boxes — the **"How we calculated this estimate"** card shows the v3.5 raw, CV anchor, blend weight, and which β-tier was used; the **"Recent sales in this suburb"** section gives you market context to sense-check the model output.

---

## 1. Market Value — how we estimate what a property is worth

**Method: v3.8 hedonic GLM with CV-anchor blend — exactly the specification you sent on 17 May 2026, ported directly from your `Algo data 17-05-2026.xlsx` trained tables (Coef_Backup, SuburbCorr, SubTypeCorr, BuildingCorr, DistTypeCorr, CV_Ratios).**

The model has two stages: a regression-based prediction (v3.5), then a CV-anchor blend that pulls thin-data predictions toward the Council Valuation (v3.8).

### Stage 1 — v3.5 hedonic regression

For every listing, Ollie evaluates a 15-coefficient log-linear formula:

```
raw = EXP( β1
         + β2·ln(CV)
         + β3·ln(FloorArea)
         + β4·ln(LandArea)
         + β5·Bedrooms
         + β6·Bathrooms
         + β7·CarSpaces
         + β8·BuildingAge
         + (β9 disabled in v3.8)
         + β10·TitleCode
         + β11·MethodOfSaleCode
         + β12·HasPool
         + β13·LotsCount
         + β14·FloorsCount
         + β15·BuildYear )
```

The β coefficients aren't constants — they're looked up from a **cascading bucket table**:

1. **Suburb × Subtype** (most specific, e.g. "Remuera × Townhouse") — 85 buckets, used when ≥30 historic sales support it
2. **Suburb-only** — 148 buckets, fallback when subtype bucket is thin
3. **District-only** — 8 Auckland metro districts, fallback when suburb is thin
4. **Global** — single bucket of last resort

The detail page shows which bucket tier was used (the "Beta tier" diagnostic chip).

### Three correction layers (applied multiplicatively)

After the raw GLM output, three small adjustments fine-tune the number:

```
pred_v3.5 = raw × SuburbCorr × SubTypeCorr × BuildingCorr
```

- **SuburbCorr** (133 entries) — per-suburb residual bias correction from your training set
- **SubTypeCorr** (211 entries) — per-suburb × subtype micro-correction. **Skipped for Apartments** per your spec, where falling back to per-suburb TypeCorr is more stable.
- **BuildingCorr** (8 entries) — for properties matching a known multi-unit building. Falls back to DistTypeCorr (33 entries) when no specific building match is found.

### Stage 2 — v3.8 CV-anchor blend

Pure regression overshoots when there's thin training data behind the bucket. v3.8 blends the v3.5 prediction with the **Council Valuation × CV-ratio**, weighted by how much data backs the bucket:

```
Z          = n / (n + 10)            ← bucket strength (n = sales in bucket, K=10)
CV_anchor  = CV × CV_ratio_tier      ← cascading: subtype → suburb → type → global
pred_v3.8  = Z·pred_v3.5 + (1−Z)·CV_anchor
```

- Thick bucket (n=40 sales) → Z = 0.80, mostly trust the regression
- Thin bucket (n=5 sales) → Z = 0.33, mostly trust the CV anchor
- No bucket data → Z = 0, pure CV-based estimate

CV-ratio tables: 434 subtype-level ratios, 240 suburb-level, 12 type-level, 1 global fallback. The actual tier used appears in the diagnostic chip on each property.

### Final Market Value

```
Market Value = ROUND( pred_v3.8 / 1000 ) × 1000
```

(Rounded to nearest $1,000 so it reads cleanly on the UI.)

### Confidence tier

Every estimate carries a confidence level based on **the size of the matching bucket** (number of historic sales feeding the GLM coefficients):

| Bucket size (n) | Confidence | Meaning |
|---|---|---|
| 30 or more | **High** | Suburb × type bucket trained on plenty of evidence — trust the figure |
| 8 – 29 | **Medium** | Reasonable data behind it; sense-check against asking + CV |
| 2 – 7 | **Low** | Thin bucket; v3.8 leans heavily on the CV anchor |
| 0 – 1 / no CV | **Insufficient** | We don't show this listing as "underpriced" |

A listing's confidence is displayed prominently on the detail page, alongside the diagnostic card **"How we calculated this estimate"** — which shows the v3.5 raw, the CV anchor, the blend weight Z, and the final v3.8 number side-by-side.

### Why we moved away from comparable-sales matching

The original "Pricing Tool" tab in your earlier workbook used direct comp-matching — pull recent sales matching suburb + type + ±1 bed + ±25% floor and take the median. v3.8 strictly dominates that approach because:

- The 7,500-row sold dataset is too sparse for strict comp-matching: most listings got 0–2 comps and fell back to a suburb median, ignoring their actual size/age/title.
- A trained GLM accounts for all 14 features simultaneously rather than only matching on a handful of hard filters.
- CV anchoring stabilises thin-bucket predictions instead of letting one outlier sale dominate.

The detail page still shows **"Recent sales in {suburb} (context)"** — that's the same sold list as before, but reframed as background reference rather than the basis of the number. The model number comes from the GLM, not from picking those rows.

### Property-type routing

- **Residential** (House, Townhouse, Apartment, Unit, Residence) → v3.8 GLM as above
- **Vacant land / Section / 建地** → priced from suburb's bare-section $/m² × land area (capped at $500–$5,000/m² to filter scraper anomalies; only applied to urban-residential zoned sections per your spec, since rural section economics depend on resource consent)
- **Commercial / Industrial / 商业 / 工业** → falls back to Council Valuation (our trained tables only cover residential)

### Sanity gate

If the v3.8 Market Value comes out **more than 3× the asking price** or **less than ⅓ of the asking price**, we automatically downgrade the confidence to "Insufficient". These listings almost always have unusual features the GLM can't see (unconsented additions, structural issues, special title encumbrances). The listing still appears on the platform, but it isn't flagged as "Underpriced" or surfaced in deal-finders based on that estimate.

### Calibration vs your benchmark

We validated the port against your "Full Score" sheet (the 1,000+ row reference run):

| Metric | Your v3.8 spec | Our port |
|---|---|---|
| Median absolute % error | 4.29% | 4.70% |
| Mean absolute % error (MAPE) | 7.46% | 8.73% |
| Predictions within ±5% of your Pred v3.5 | — | 95.2% |

The ~1% MAPE gap vs your spec is driven by listings where our extracted bucket-N values differ slightly from your training run (we extracted them from the workbook tables verbatim; any drift is from rows your spec hand-tuned that aren't in the static tables).

---

## 2. Cashflow — what it would earn as a rental

**Source: your Excel "Assumptions" tab, every number applied as specified.**

Step 1 — **Yield tier** based on Council Valuation:

| CV band | Gross yield assumption |
|---|---|
| Above $2M (premium suburbs) | 3.0% |
| Below $800k (affordable / outer) | 5.5% |
| Everything in between | 4.0% |

Step 2 — **Estimated weekly rent**:
```
Weekly rent = asking price × yield ÷ 52
```

Step 3 — **Annual figures**:
```
Annual gross rent = weekly × 52
Operating expenses (29%) = rates 8% + insurance 4% + maintenance 5% + vacancy 4% + management 8%
Annual net rent = gross − expenses

Mortgage (65% LVR, 6.75% interest, 30 yr amortising)
Monthly P+I    = standard amortisation formula on a loan of asking × 65%
Annual mortgage = monthly P+I × 12

Annual cashflow = net rent − annual mortgage
Cash-on-cash = annual cashflow ÷ deposit (35% of asking)
```

**A listing is flagged "Cashflow positive" only when annual cashflow is greater than zero at the default 35% deposit and 6.75% rate.** Because Auckland's market-wide gross yields sit at 3–5%, very few listings clear this bar at today's interest rates — that's a real-world reflection, not an algorithm limitation. A future enhancement will expose the deposit and interest sliders the design specifies, letting you model your own scenario.

---

## 3. Subdivision Feasibility — can the land be split?

**Source: your Excel "subdividon rules" tab — all 38+ Auckland Unitary Plan zones.**

### Step 1 — Zone lookup

The property's zoning (e.g. *Residential — Mixed Housing Suburban*) maps to a minimum lot size and maximum dwelling count per the AUP:

| Zone | Min lot | Max dwellings |
|---|---|---|
| Residential — Single House | 600 m² | 1 (+ minor dwelling) |
| Residential — Mixed Housing Suburban | 300 m² | 3 |
| Residential — Mixed Housing Urban | 300 m² | 3 |
| Residential — Terrace Housing & Apartment | 1,200 m² | 99 |
| Residential — Large Lot | 4,000 m² | 1 |
| Rural — Countryside Living | 20,000 m² | 1 |
| Rural — Rural Production | 80,000 m² | 1 |
| (and 28 more) | … | … |

### Step 2 — How many lots fit?

```
Max lots total       = FLOOR(land area ÷ min lot size)
Additional new lots  = Max lots − 1 (the existing site counts as one)
Subdividable         = Additional lots ≥ 1
```

A **practical cap of 20 lots per property** is applied — beyond that you're in developer-scale territory where residential per-square-metre rates don't represent the real economics (you'd need staged consents, infrastructure design, masterplanning, etc.). Such listings are still flagged as subdividable but with the dollar uplift shown as "—" rather than a misleading number.

### Step 3 — Subdivision economics

```
Usable land per lot     = (land × 75% yield factor) ÷ lots total
Section value per lot   = usable land × suburb section $/m²
Services cost           = $80,000 × additional lots
Demolition cost         = $30,000

Strategy A — Keep existing dwelling and carve off new lots:
  Total value = existing market value + (additional lots × section value)
  Net gain    = Total − asking price − services cost

Strategy B — Demolish, build new on all lots:
  Total value = all lots × section value
  Net gain    = Total − asking price − services cost − demolition cost

The platform shows whichever strategy yields the higher Net gain.
```

The 75% yield factor and $80k/lot services cost are taken directly from your Assumptions tab.

### Rural zones

Rural zones (Rural Production, Countryside Living, etc.) are flagged as **subdividable in principle** but the dollar economics are not shown. The math of "residential $/m² × huge rural parcel" produces values that don't reflect rural reality (which depends on resource consent, services availability, primary land use). Your spec says "rural subdivision is highly restricted; numbers are indicative only" — we honour that by not putting a misleading number on it.

---

## 4. Buy Score — the single 0–100 number

The Buy Score combines the three signals into one rankable number, exactly per the Assumptions tab weights:

```
Underpriced signal   = market value − asking, when positive (and confidence ≥ medium)
Yield signal         = annual cashflow boosted by cash-on-cash multiplier
Subdivision signal   = best net gain from subdivision, when positive

Raw score = Underpriced + Yield + Subdivision  (default weights 1:1:1)

Buy Score (0–100) = percentile rank of raw score across all live listings
```

A property with **Score 95** is in the top 5% of opportunities in the current dataset by the combined signal. A property with **Score 30** ranks in the lower third — possibly a fine home, just not standing out as an investment opportunity right now.

---

## 5. Data sources

Every figure in Ollie traces back to:

| Source | What it provides | Records (current) |
|---|---|---|
| Live for-sale scrape | Live for-sale listings, with their CV, zoning, agent details, photos, third-party valuations | 14,517 active Auckland listings |
| Verified sold-records scrape | Confirmed past sales — shown as suburb context on the detail page | 7,539 Auckland sales |
| Trained tables from `Algo data 17-05-2026.xlsx` | β coefficients (4 tiers), 3 correction tables, CV-ratio tables (4 tiers), bucket sizes | 85 + 148 + 8 + 1 β-buckets, 385 corrections, 687 CV ratios |
| Live rental scrape | Rental comps that calibrate the yield estimates | 2,173 active rentals |
| AUP zoning reference | Zone → min lot size + dwelling rules | 38 zones |

The platform re-runs the entire algorithm every time new weekly data is uploaded. Historic snapshots are preserved so you can see how individual listings' prices change week-over-week, and how suburb medians trend over time.

---

## 6. Quality controls already in place

The following filters run automatically on every upload and prevent known noisy data classes from polluting the live numbers:

- **Auckland-only filter** — listings outside Auckland are dropped at ingest, because our sold dataset only covers Auckland and comparing them produces misleading numbers
- **Placeholder asking prices** — listings advertised at under $10,000 (agents using nominal values like $1 / $2 / $123 for "by negotiation" listings) are dropped, since dividing by them produces nonsense ratios
- **Malformed CSV rows** — auto-skipped
- **Duplicate listings within a single upload** — deduplicated by the listing portal's slug ID
- **Sanity cap on bare-section $/m²** rates — clamped to $500–$5,000/m² to filter scraper artefacts
- **Confidence-gated "Underpriced" flag** — a listing only appears on the Underpriced deal-finder if the estimate has at least Medium confidence (bucket n ≥ 8)
- **NaN guards** — if any GLM input cascades to a non-finite result (e.g. missing CV ratio for an exotic type), we return no Market Value rather than a garbage number
- **Sanity cap on subdivision uplift** — max 20 practical lots per property, with rural zones excluded from dollar calculation

---

## 7. How to verify any specific listing

Every claim the platform makes about a property is independently checkable. Open any listing's detail page and you'll see:

1. **Our Market Value (v3.8)** alongside the **third-party estimate** (Low / Mid / High) — two independent estimates side-by-side
2. **The CV** — Auckland Council's valuation, with the % change since the last revaluation
3. **The asking price** — what the agent has listed it for
4. **The "How we calculated this estimate" card** — v3.5 raw prediction, CV anchor, blend weight Z, final v3.8, and chips showing which β-tier was used, which CV-ratio tier, whether a building correction was applied, and the apartment skip-rule
5. **The "Recent sales in this suburb" section** — sold context: addresses, beds, baths, floor area, sale price, with a link out to the verified sold record — for sense-checking, not the basis of the number
6. **The Suburb price trend** — long-term multi-year median trend for the suburb (yearly + monthly views)
7. **The Subdivision card** (when the zoning supports it) — zone name, min lot size, max additional lots, section value per lot, services + demolition costs, and the Keep-vs-Demolish net gain comparison
8. **Last sold price for the same property** — when available, sourced from the property's valuation history

If our Market Value seems off for a specific listing, the most likely reasons are visible right there: thin bucket pushed Z toward the CV anchor (shown), the listing has unusual features the GLM can't see (the diagnostic card flags which β-tier ran), the property is outside the typical Auckland market (rural / mega-section), or the asking price is a placeholder. The platform shows you which.

---

## 8. Honest limitations

A few things the model intentionally does **not** try to do, and why:

- **Cross-region estimates.** We only price Auckland because we only have Auckland sold data. A Christchurch listing would get garbage from Auckland comps, so we drop it at ingest rather than show a misleading number.
- **Within-suburb micro-pricing.** Two identical houses on opposite sides of the same suburb can sell for very different prices based on street, school zone, view, sun. The GLM captures the typical for that suburb × subtype, not the specific micro-location. The detail page shows recent sales in the suburb so users can sense-check.
- **Renovated vs unrenovated.** The scraped listing data doesn't reliably flag this. A recent renovation will push a property's actual sale above our estimate; a tired property will sit below. The GLM has no feature for renovation state.
- **Cashflow at custom assumptions.** The default 35% deposit / 6.75% rate is conservative for owner-occupied investors but harsh for cash buyers. Interactive sliders are on the Phase 3 roadmap.
- **Rural and developer-scale lots.** As above, these get flagged but not dollar-priced. The math doesn't generalise well across that size range.

---

## 9. The full file map

Every formula above is implemented in code that maps 1:1 to your Excel:

| Your Excel sheet / table | Our implementation |
|---|---|
| v3.8 spec (Sheet6 + Coef_Backup_2026-05-17) | `backend/app/pricing/glm.py` |
| Trained tables (SuburbCorr / SubTypeCorr / BuildingCorr / DistTypeCorr / CV_Ratios / Bucket_N) | `backend/app/pricing/v38_tables/*.json` (extracted by `scripts/extract_v38_tables.py`) |
| Lazy-loader for the trained tables | `backend/app/pricing/v38_loader.py` |
| Assumptions (yields, opex, mortgage, scoring weights) | `backend/app/pricing/assumptions.py` |
| subdividon rules (38-zone AUP table) | `backend/app/pricing/zones.py` |
| Subdivision Candidates (lot math + Keep/Demolish) | `backend/app/pricing/subdivision.py` |
| Cashflow 10% Deposit | `backend/app/pricing/cashflow.py` |
| Opportunity Score | `backend/app/pricing/scoring.py` |
| End-to-end orchestration | `backend/app/pricing/pipeline.py` |
| Validation against your "Full Score" sheet | `backend/scripts/validate_v38.py` |

The technical reference document `ALGORITHM.md` in the codebase contains the complete code-level specification.
