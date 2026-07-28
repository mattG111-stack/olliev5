# Ollie Pricing Algorithm — Rules Reference

This is the single source of truth for how every value on the property page is computed. When something looks wrong, start here.

---

## 1. Valuation pipeline (per-listing entry point)

Every for-sale listing runs through `pipeline.run()` → which calls `comps.valuate()` for the market value. The route depends on **property type**:

```
property_type contains "vacant" or "section"  →  bare-section pricing
property_type contains "commercial" / "industrial" / "other -"  →  CV fallback
otherwise  →  comp-matching
```

**The English-only keyword check is a known bug.** Chinese types like `建地` (vacant land) or `独立屋` (detached house) fall through to comp-matching even when they shouldn't.

### Route A — Bare-section pricing
For sections / vacant land:
```
market_value = round(land_area × suburb_bare_section_$_per_m2, -3)
```
Where `suburb_bare_section_$_per_m2` =
1. Median of all `(sold_price / land_area)` ratios in the same suburb for properties with `property_type` containing "vacant"/"section" and `land_area > 50 m²`
2. **Clamped to `[$500, $5,000] per m²`** to filter scraper junk
3. Falls back to **$1,000/m²** if suburb has no vacant sales in our sold data

### Route B — Commercial/Industrial → CV fallback
```
market_value = cv_numeric  (rounded to nearest $1,000)
confidence = "low"
```
Used only if CV exists, else returns no estimate.

### Route C — Comp-matching (the main residential path)
Match sold listings where ALL of:
- Same `suburb` (string-exact)
- Same `type_bucket` (apartment / townhouse / unit / house / lifestyle / lifestyle_bare / section / commercial)
- `beds` within ±1
- `baths` within ±1
- `floor_area` within ±25%
- Sold price ≥ $50,000

Then:
```
market_value = round(median(sold_prices), -3)
```

**Cascading fallback** if no comps:
1. Drop type-bucket filter (relax type)
2. If still empty: widen to beds±2, baths±2, floor±50%
3. If still empty: suburb-wide median
4. If still empty: use CV as fallback (if CV exists)
5. If still: `market_value = None`

### Confidence tiers (comps count)
- `high` ≥ 10 comps
- `medium` 3–9
- `low` 1–2
- `insufficient` 0

### Type buckets
| Bucket | Triggered by property_type containing |
|---|---|
| `apartment` | "apartment", "ownership home unit" |
| `townhouse` | "townhouse", "terrace" |
| `unit` | "unit" |
| `lifestyle` | "lifestyle" + "improved" |
| `lifestyle_bare` | "lifestyle" + ("vacant" / "section" / "bare") |
| `section` | "vacant" or "section" |
| `commercial` | "commercial" or "industrial" |
| `house` | everything else (default) |

---

## 2. Subdivision feasibility

### Step 1 — Zone lookup
`zones.lookup(zoning)` returns `{min_lot_m2, max_dwellings, allows_minor}` if it's a residential zone, else `None` (non-subdividable).

### Step 2 — Lot count
```
max_lots_total = FLOOR(land_area / min_lot_m2)
additional_lots = max(0, max_lots_total − 1)
is_subdividable = additional_lots >= 1
```

### Step 3 — Section value source
- If suburb has ≥5 bare-section sold comps → method = `bare_comps`
- If suburb has 1–4 → method = `cv_proxy`
- Else fallback to default $1,000/m² → method = `default`

### Step 4 — Economics
```
usable_land = land_area × 0.75            (subdivision yield factor)
section_land_per_lot = usable_land / max_lots_total
section_value = section_land_per_lot × $_per_m²

services_cost = $80,000 × additional_lots
demolition_cost = $30,000

# Strategy A — Keep existing dwelling
keep_total = market_value + additional_lots × section_value
keep_net_gain = keep_total − asking − services_cost

# Strategy B — Demolish, build new
demo_total = max_lots_total × section_value
demo_net_gain = demo_total − asking − services_cost − demolition_cost
```

Pick whichever strategy has the higher net gain.

**Known bug — rural Lot Inflation**: For rural zones with huge `min_lot_m2` (e.g. Rural Production at 80,000 m²), a 16-hectare parcel divides into 2 lots of ~60,000 m² each. `section_value = 60,000 × $1,000/m² = $60M per lot` — clearly absurd. Section pricing is calibrated for ~300–1,000 m² residential plots, not 60,000 m² rural blocks. **Needs a cap on `section_land_per_lot` (e.g. min(actual, min_lot_m2)) or different valuation for rural.**

---

## 3. Cashflow

### Step 1 — Yield tier (based on CV)
- CV > $2M → 3% gross yield
- CV < $800k → 5.5% gross yield
- Otherwise → 4% gross yield
- CV missing → 4% default

### Step 2 — Rent estimate
```
est_weekly_rent = asking_price × yield_tier / 52
```

### Step 3 — Annual figures
```
annual_gross_rent = weekly × 52
opex = annual_gross × 0.29           (rates 8% + insurance 4% + maintenance 5% + vacancy 4% + management 8%)
annual_net_rent = annual_gross − opex

# Mortgage
loan = asking × 0.65                  (65% LVR)
annual_mortgage = loan × 0.0675       (interest-only approximation at 6.75%)

annual_cashflow = annual_net_rent − annual_mortgage
deposit = asking × 0.35
cash_on_cash = annual_cashflow / deposit
```

`is_cashflow_positive` = `annual_cashflow > 0` (currently almost never true given Auckland yields)

---

## 4. Opportunity score

Three signals, combined raw then normalised:

```
underpriced_signal = max(0, 1 − asking/market_value)     # discount %
yield_signal       = cash_on_cash                          # can be negative
subdivision_signal = best_net_gain / asking               # uplift %

opportunity_score (raw) = w1*underpriced + w2*yield + w3*subdivision    (default w=1,1,1)
opportunity_score_pct   = percentile-rank of raw across the whole batch (0..100)
```

`is_underpriced` = `asking < market_value × 0.95` (i.e. listed ≥5% below estimate)

---

## 5. Predicted derivative outputs
- `predicted_list = round(market_value × 1.05)`
- `predicted_days = median(days_on_market) for suburb` (sold data)
- `pred_vs_cv = (market_value / cv) − 1`
- `pred_vs_listing = (market_value / asking) − 1`

---

## 6. Ingest filters & dedupe

### For-sale row rejected if:
- No `suburb`
- ALL of `beds`, `floor_area`, `cv`, `asking` are null (totally empty row)

### Sold row rejected if:
- No `suburb`
- No `sale_price` or `sale_price < $10,000`
- No `beds` AND no `floor_area`

### Rent row rejected if:
- No `suburb`
- Rent missing, `< $100/wk`, or `> $10,000/wk` (filters scraper junk)
- No `beds` AND no `floor_area`

### Dedupe
Within a single CSV, duplicate `slug_id` rows are dropped (last occurrence wins). Across batches, duplicates are kept (that's how history works).

### Retention
Keep the **last 12 batches** per type+region. Older auto-pruned on each upload.

---

## 7. Known bugs / sanity gaps

| # | Bug | Impact | Fix |
|---|---|---|---|
| 1 | Chinese type labels (`建地`, `独立屋`) fall through to comp-matching | Wildly wrong estimates for Chinese-typed listings | Add Chinese keywords to `VACANT_TYPE_KEYWORDS` etc. |
| 2 | Non-Auckland suburbs (Halswell, Christchurch) get matched against Auckland sold | Bogus medians from cross-region comps | Filter for-sale ingest to Auckland region only, OR scope sold lookups by region |
| 3 | Rural subdivision math multiplies massive land area × residential $/m² | $50–130M absurd uplift values | Cap `section_land_per_lot` at `min_lot_m2`, OR exclude Rural zones from subdivision |
| 4 | No sanity check `market_value vs asking_price` | Listings show 15× their asking as "Underpriced" | Add gate: if `market_value > 3 × asking`, downgrade confidence to "insufficient" |
| 5 | `is_underpriced` flag triggers on bad estimates | False positives on the Underpriced deal-finder | Gate by confidence tier ≥ medium |
| 6 | Default per-m² $1,000 used when no comps | Plausible for urban Auckland, wrong for rural | Per-zone or per-district defaults |

---

## 8. Magic numbers (from `assumptions.py`)

| Constant | Value | Where it comes from |
|---|---|---|
| `COMP_BEDS_TOL` | 1 | Client's Excel "Pricing Tool" |
| `COMP_BATHS_TOL` | 1 | Client's Excel |
| `COMP_FLOOR_PCT` | 0.25 | Client's Excel |
| `COMP_MIN_PRICE` | $50,000 | Client's Excel |
| `LIST_MULTIPLIER` | 1.05 | Client's Excel |
| `YIELD_PREMIUM` (CV > $2M) | 3% | Client's Excel assumptions |
| `YIELD_DEFAULT` | 4% | Client's Excel assumptions |
| `YIELD_AFFORDABLE` (CV < $800k) | 5.5% | Client's Excel assumptions |
| `OPEX_TOTAL` | 29% | Client's Excel (rates 8 + insurance 4 + maint 5 + vacancy 4 + mgmt 8) |
| `LVR` | 65% | Client's Excel |
| `MORTGAGE_RATE` | 6.75% | Client's Excel (NZ 1-yr fixed investor rate as of May 2026) |
| `SUBDIVISION_YIELD_FACTOR` | 75% | Client's Excel (allows for setbacks, driveways) |
| `DEMOLITION_COST` | $30,000 | Client's Excel |
| `SERVICES_COST_PER_LOT` | $80,000 | Client's Excel |
| `DEFAULT_SECTION_PRICE_PER_M2` | $1,000 | Conservative Auckland fallback |
| `SECTION_PRICE_MIN/MAX` | $500–$5,000 | Sanity band for bare-section $/m² calc |
| `BATCH_RETENTION_LIMIT` | 12 batches | Storage management |

---

## 9. File map (where each rule lives)

| File | What's in it |
|---|---|
| `app/pricing/assumptions.py` | All the magic numbers + helper predicates (`is_vacant_type`, `is_commercial_type`, `confidence_tier`, `expected_yield_for_cv`) |
| `app/pricing/comps.py` | Comp-matching engine: `SoldDataset` class + `valuate()` |
| `app/pricing/subdivision.py` | `compute()` — zone lookup + lot math + Keep-vs-Demolish |
| `app/pricing/cashflow.py` | `compute()` — yield + opex + mortgage |
| `app/pricing/scoring.py` | `signals()` + `percentile_rank_0_100()` |
| `app/pricing/pipeline.py` | Top-level `run()` that orchestrates all of the above |
| `app/pricing/zones.py` | AUP zone → `(min_lot_m2, max_dwellings, allows_minor)` mapping |
| `app/ingest.py` | Row-level filters + dedupe + retention |

---

## 10. Validation expectations

When this is working well on Auckland-only data:
- 85–95% of estimates should be within ±30% of asking
- Less than 5% of listings should have `confidence=insufficient`
- Subdivision uplift never exceeds 5× asking on residential zones
- Cashflow-positive count is structurally low (Auckland yields)
