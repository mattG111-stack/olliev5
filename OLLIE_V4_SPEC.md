# Ollie — v4 Pricing, Buy Price & Subdivision (Consolidated Spec)

**This is the single source of truth for how Ollie prices, finds deals, and assesses
subdivision — as agreed with the client across June 2026.** It supersedes the
earlier v3.5 / v3.8 specs and the various interim messages.

There are **three numbers** shown for every listing:

| Number | Plain meaning | How it's worked out |
|---|---|---|
| **List price** | What the agent is asking | Straight from the listing |
| **Buy price** | What you should pay to acquire it | Acquisition logic (§2) |
| **Ollie's valuation** | What the property is independently worth | The model (§1) |

> **No formulas or algorithm internals are shown to end users.** Labels only
> (e.g. "based on 8 recent comparable sales"), never "asking × 0.95", "hedonic",
> "v3.5", etc. The source websites (the scrape providers) are **never named** in
> the product UI either.

---

## 1. Ollie's Valuation (the model value)

The independent estimate of what a property is worth. This is the v4 model —
**it is NOT changed by the buy-price or subdivision logic; those use it as an input.**

```
Ollie's valuation = Hedonic × PoolFactor × SubTypeFactor × BuildingFactor
```

- **Hedonic** = `EXP( Σ βᵢ·Xᵢ )` over **[CV, floor, land, beds, baths, cars, age, title, sale_method]**
  using the β-set from the most specific tier that has data:
  **suburb×type → suburb → district → global**.
  *(Land and beds ARE included — the client's Excel tool had those two input cells
  blank, which is why its number differed from ours by ~2%. Our engine is correct.)*
- **PoolFactor** = 1.029 if the property has a pool, else 1.000.
- **SubTypeFactor** = median(actual sale ÷ hedonic) for that suburb×type, capped 0.5–1.5.
  Apartments skip the suburb×type factor and fall back to a type-level factor.
- **BuildingFactor** = median(actual sale ÷ prediction) for that specific building
  (apartments only, needs ≥2 sales in the complex), capped 0.3–1.5, else 1.

**Data-quality guards (so a bad input never produces a silly number):**
- Correction tables and CV ratios are clamped to a sane range at load time.
- A missing floor area for a dwelling is imputed to a typical size for its type
  (so the estimate stays sane instead of inflating).
- If the valuation comes out implausible vs the asking price (above 1.6× or below
  0.5×) the council CV behind it is almost certainly a scraping error, so the
  valuation is withheld rather than shown wrong.

**Calibration:** validated against the client's "Full Score" / Sheet11 benchmark —
asking-path ~4.7% MAPE, model-path ~8.5% MAPE, matching his own figures.

---

## 2. Buy Price (acquisition layer)

What you should pay. Uses Ollie's valuation as an input.

### 2a. Comparable sales — a past sale counts only if ALL true
- same suburb
- same property type
- land within ±15%
- (looser tiers relax the above — see cascade)
- **arm's-length:** exclude freehold houses that sold below 75% of their CV

### 2b. Cascade comp search (tightest tier with 2+ comps wins)
| Tier | Match rule |
|---|---|
| 1 | suburb + type + beds±1 + baths±1 + land±15% |
| 2 | suburb + type + beds±1 + land±15% |
| 3 | suburb + type + beds±1 |
| 4 | suburb + type |
| 5 | district + type + beds±1 |
| 6 | district + type |

This is the same "tightest data wins" idea the valuation model already uses.
**Validated coverage: ~96% of listings match at some tier; ~4% fall through.**

### 2c. Area value (what the comps say it's worth)
```
area value = Ollie's valuation × average( each comp's sale ÷ that comp's own valuation )
```
Comp ratios outside 0.5–2.0 are dropped (that comp's CV is unreliable).
If no comps match at any tier → **area value = Ollie's valuation** (the ~4%).

### 2d. The buy price
```
If an asking price exists:   buy = 95% × MIN(asking, area value)   ← never above the list price
If no asking price:          buy = 95% × area value
```
"Minus 5%" is the buyer's discount. Capping at the asking price means we never
suggest paying more than what's being asked.

### 2e. Market position label
- asking > area value × 1.05 → **Over market**
- asking < area value × 0.95 → **Under market**
- otherwise → **On market**

---

## 3. Margin (the deal signal)

```
margin = (Ollie's valuation − list price) ÷ list price
```
Positive (green) = asking sits below what the property is worth = a potential deal.
Shown in the table as **two columns — Margin $ and Margin %** — and sortable.
Implausible margins (driven by a bad CV) are suppressed.

---

## 4. Subdivision

### 4a. Feasibility
```
usable land  = land × (1 − road allowance)          [allowance 10%]
section size = zone minimum lot

IF the zone allows only 1 dwelling per lot (Single House, Large Lot, Rural):
    → NEVER subdividable, regardless of land size.

ELSE (Mixed Housing Suburban/Urban, Terrace & Apartment):
    sections     = FLOOR(usable land ÷ section size)
    subdividable = sections ≥ 2
    dwellings    = sections × max dwellings per lot
```

> **Single House Zone is NEVER subdividable** — confirmed by the client:
> *"single house zone is exactly that one house cannot be subdivided at all."*
> Same for any 1-dwelling-per-lot zone (Large Lot, all Rural).
> Multi-dwelling zones get their sections from land size (his written §6).

When subdividable, show **both sections and dwellings**.

> ⚠️ **This is the one area that changed several times** (video said cap → written
> §6 said land-driven → verbal confirmed Single House can't subdivide). The rule
> above reconciles all three. **Final point to lock with the client:** for a *large*
> Mixed-Housing site, are the sections purely land-driven (his §6 — e.g. a 3,000 m²
> MHU site → ~10 sections), or also capped at the max-dwellings number? Current
> build caps; his written §6 does not. **Needs his one-line confirm.**

### 4b. Value & profit
```
section value = section $/m² rate × section size
gross sales   = sections × section value
subdivision cost = (new sections) × $80,000        [new sections = sections − 1; dev-contribution + services]
selling cost  = gross sales × 3%
acquisition cost = buy price × 2%
profit = gross sales − buy price − subdivision cost − selling cost − acquisition cost
```

### 4c. Section $/m² rate — derived automatically from sold data
Bare-section *sales* are too sparse to use (only ~16 in the dataset). Instead the
rate is the **council land value ÷ land area**, taken as the **median per suburb**
across that suburb's recent sales — **215 suburbs covered with 3+ sales each**,
e.g. Remuera ~$3,200/m², Henderson ~$1,170/m², Glen Eden ~$930/m². Suburbs with
too little data use a default rate. *(Council land values lag the market slightly,
so this is mildly conservative — the safe direction for a profit estimate.)*

**This is computed automatically on every upload — there is no Section Rates sheet
to maintain.** Each time a fresh sold batch is uploaded, the per-suburb rates are
recomputed from it, so they always track the latest market. The admin can review
the derived per-suburb rates on the weekly upload tab to sanity-check them.

---

## 5. Zone rules (min lot size · max dwellings per lot)

| Zone | Min lot | Max dwellings/lot | Subdividable? |
|---|---|---|---|
| Single House | 600 m² | 1 | **Never** |
| Mixed Housing Suburban | 300 m² | 3 | up to 2 extra |
| Mixed Housing Urban | 300 m² | 3 | up to 2 extra |
| Terrace Housing & Apartment | 1,200 m² | no limit | land-driven |
| Large Lot | 4,000 m² | 1 | Never |
| Rural & Coastal Settlement | 2,500 m² | 1 | Never |
| Countryside Living | 20,000 m² | 1 | Never |
| Rural Production | 80,000 m² | 1 | Never |
| *(full 39-zone table on the client's Sheet9)* | | | |

---

## 6. What the user sees

- **Listings table:** List price · Buy price · Est. value (Ollie's valuation) ·
  Margin $ · Margin % · Yield · Lots · Days · Buy score · Flags. Sortable; a loading
  indicator while pages fetch.
- **Property page:** the three numbers, confidence, likely range, margin vs list
  price, and subdivision (sections / dwellings / premium) — all in plain language,
  no formulas. Stale/bookmarked URLs auto-redirect to the current week's data.
- Removed: agent contact card and the "view original listing" deep link.

---

## 7. Data sources & refresh

| Source | Provides | ~Records |
|---|---|---|
| For-sale scrape | Live listings: asking, CV, zoning, specs, third-party estimate | ~14,500 active |
| Sold-records scrape | Confirmed sales → comps + council land values for section rates | ~7,500 |
| Rental scrape | Yield calibration | ~2,200 |
| Trained tables | β coefficients, correction & CV-ratio tables | from the client's workbook |

Every upload re-runs the whole pipeline; a post-ingest **audit** flags anomalies
(blown-up values, garbage CVs, dead suburbs) on the admin page before anything is trusted.

---

## 8. Status & open items

**Built & validated (staged, not yet live):**
- v4 valuation, buy-price cascade engine (matches the client's approved 20-property sample to the dollar), margin columns, naming/UI cleanup, subdivision feasibility (cap rule).

**Ready to build now (unblocked):**
- Subdivision profit using section rates derived from council land values (§4b/§4c).

**To confirm with the client:**
1. **Big Mixed-Housing sites (§4a):** Single House / Large Lot / Rural = never
   subdividable is locked. The open question is *multi-dwelling* zones — sections
   purely land-driven (his §6) or capped at the max-dwellings number? One-line confirm.
2. **Section rate source (§4c):** we derive it from council land values (215 suburbs
   covered) rather than the empty Section Rates sheet — confirm he's happy.

**Then to build:** subdivision profit (§4b/§4c) — quick once the two points above land.

**Go-live (held until sign-off):** apply migrations → re-ingest → push frontend + backend.
This single release bundles: v4 valuation, buy price, margin columns, "Ollie's
valuation" naming, formula-hiding, brand-name removal, stale-URL redirect, and
subdivision (feasibility now, profit once §4b/c is built).
