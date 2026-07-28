# How I Would Build the Valuation System

*An honest, from-scratch design — written by Claude, setting aside the plans we've been handed, to answer Hamza's question: "if it were up to you, how would you do it?"*

This is not a criticism of Matthew's method. As it turns out, his instinct is ~80% of the right answer (see §8). This is what I'd build if I owned the problem and had the data we now have.

---

## 1. The one idea

> An AVM's job is **not** to spit out one magic number. It's to produce a **well-calibrated estimate with an honest confidence band**, that **degrades gracefully** as the data thins, and whose **accuracy we can actually prove**.

Everything below follows from that sentence. The reason our valuation has felt like it "changes every day" is that we've been arguing about *which single method is right* — comps vs CV-ratio vs hedonic. The professional answer is: **you don't pick one. You run several, weight them by how much you trust each one for that specific property, and you always show a range.**

That's how Zillow's Zestimate, CoreLogic, and homes.co.nz all work under the hood. None of them is a single formula.

---

## 2. What every good AVM does (the principles)

1. **Anchor on CV, but don't trust it blindly.** In NZ the sale-price-to-CV ratio is the single most predictive feature there is. CV is a free, market-wide, professionally-set baseline. Use it. But CV goes stale between revaluations and overstates cross-lease/unit titles — so it's an anchor, not gospel.
2. **Comps where the data is dense, models where it's thin.** Never force one method onto a property it doesn't fit.
3. **Time-adjust everything.** A sale from 18 months ago is not today's value. The market moves; the model must move with it.
4. **Segment first.** A bare section, a CBD apartment, a cross-lease unit, and a lifestyle block are four different animals. Don't run them through one pipe.
5. **Output a range, not a point.** "$1.15M–$1.30M, most likely $1.22M" is honest. "$1,223,418" is a lie dressed as precision.
6. **Measure yourself.** Hold out recent sales, predict them blind, and report the error. If you can't say "we're accurate to ±X%," you don't have a valuation system — you have a guess.

---

## 3. The data we have, and what each piece is good for

| Data | Strongest signal for | Watch out for |
|---|---|---|
| **CV (rateable value)** | The baseline anchor; the CV-ratio backbone | Stale between revals; overstates cross-lease/unit |
| **Sold prices + date** | Direct comps; the market trend over time | Sparse per-property; noisy individually |
| **Beds/baths/cars/floor/land** | Like-for-like comp matching; hedonic features | Missing/wrong values; cars is new so thin history |
| **Type + title** | Segment routing (house/section/unit/lifestyle) | Mislabelled listings |
| **Suburb / district** | Geographic cascade for thin areas | Suburb boundaries vary in size |
| **Zoning** | Subdivision potential; section value | — |

The key unlock Matthew keeps pointing at is real: **sold data with cars** lets us match like-for-like far better than before. That's genuinely valuable. It just isn't, on its own, enough to "pinpoint every house" — because most individual properties have only a handful of true recent comps.

---

## 4. The design — three estimators, then blend

Run all three for every standard house. Each returns a **value + a confidence**.

### Estimator A — CV-ratio (the anchor)
- For every sold property, compute `sale ÷ CV`.
- Build a **time-adjusted ratio per suburb** (cascade to district, then region if thin), over a rolling recent window, with a trend line so we project it to *today*.
- `Value = CV × ratio(suburb, today)`.
- **Robust, almost always available, fully explainable.** This is Matthew's fallback — and it's a great backbone.
- Confidence ∝ number of recent sales + how tight the ratio spread is.

### Estimator B — comparable sales
- Find the *k* nearest sold comps (suburb → widen), matched on type, beds, baths, land, floor, cars, recency.
- Adjust each comp for its differences (floor $/m² + a land component + a CV-ratio nudge).
- `Value = recency-and-similarity-weighted median of adjusted comps`.
- **Best where data is dense** (standard suburban stock — most of the book).
- Confidence ∝ number, closeness, and recency of comps.

### Estimator C — hedonic / ML (gradient-boosted trees)
- Train a GBM on all sold data: `target = log(sale price)`, features = CV, land, floor, beds, baths, cars, age, type, title, suburb-encoding, zoning, coastal flag, sale month.
- Captures non-linear interactions a straight-line model misses, with **monotonic constraints** (more land never lowers value) to stop it misbehaving.
- **Used everywhere, but trusted most where comps are thin and the property sits well inside the training data.**
- Confidence collapses automatically when the property is an outlier (e.g. $5M+, or a one-off) — which is exactly the premium problem, solved structurally instead of with a hard $5M cut-off.

### The blend
Combine the three **weighted by precision** (inverse of each one's uncertainty), then clip to a sanity band around CV. Where one estimator is unreliable, its weight quietly drops and the others carry the property. Output a **central estimate + an 80% interval** from the spread.

This is the whole trick: no method is "the" method. The property decides which ones it trusts.

---

## 5. Segment routing (before any blending)

| Segment | How it's valued |
|---|---|
| **Standard freehold house** | Full A+B+C blend |
| **Bare section / land** | Land m² × suburb's sold land $/m², time-adjusted. **No house signal.** (Matthew is exactly right here.) |
| **Apartment / unit** | Floor $/m² + CV-ratio; comps within the same complex if any. No land. |
| **Cross-lease / unit-title** | Down-weight CV (it overstates), lean on comps + floor $/m² |
| **Lifestyle** | Split in two: dwelling value (blend) **+** land value at *rural* $/m² (much lower than residential), then sum |
| **Premium / thin data ($5M+ or far outside training)** | Widen the band hugely or decline to value; show comps + asking. Don't fake precision. |

Routing first is what stops a section being "compared to houses." It's not a patch — it's the architecture.

---

## 6. The part almost everyone skips: calibration

Every upload, automatically:
- Hold out the most recent ~10% of sales. Predict them **as if unseen.**
- Report three numbers in the admin panel:
  - **Median absolute error %** (how far off we are on a typical property)
  - **% of estimates within ±10%** (the headline accuracy figure)
  - **Interval coverage** — does our "80% band" actually contain 80% of real sales? (If not, the bands are dishonest and we fix them.)

This turns "trust me" into "here's our error rate this week." It's also how you *win the client's confidence permanently* — you stop debating opinions and start showing measured accuracy.

---

## 7. The deal signal

A property is flagged a **deal only when the asking price sits below the *lower bound* of the estimate band** — not below the midpoint.

That single rule kills almost every false positive we've been chasing. You only shout "deal" when the asking is below even the conservative end of what the data supports.

---

## 8. Where Matthew is right — and the honest trade-off

He's right about more than he's given credit for:
- **CV-ratio fallback** = Estimator A. Correct backbone for NZ.
- **Section = land × $/m²** = exactly the section route. Correct.
- **Keep it explainable.** This is the big one. For an *acquisition* tool, being able to look a vendor in the eye and say *"your area sells 5% over CV, yours is priced at CV, so there's room"* may be worth **more than the last few percent of accuracy** a black-box ensemble would buy. Explainability has real commercial value here.

What I'd add on top of his pure waterfall:
1. **Blend** the methods by confidence instead of strict either/or (a thin comp set shouldn't fully override a strong CV signal, and vice-versa).
2. **Time-adjust** every sale and ratio.
3. **Ranges, not points.**
4. **Backtested accuracy**, shown every week.
5. Proper **segment routing** for units / cross-lease / lifestyle.

The honest trade-off: my full design is a few percent more accurate on average, but **less explainable**. Matthew's is slightly less accurate on the tails but **bulletproof to explain**. For this business, that's not obviously the wrong call.

---

## 9. What I'd actually ship

Not the whole thing on day one. I'd:

1. **Build Matthew's transparent waterfall now** — comps → CV×ratio → section land rate. It's 80% of the value, it's fast, and the client can defend every number. Ship it.
2. **But structure the code so every step returns `value + confidence + range`,** not a bare number.
3. That way the comp-blend (Estimator B weighting), the GBM (Estimator C), the time-adjustment, and the calibration panel can be **slotted in later without a rewrite.**

In other words: ship Matthew's version as **v1 of the right architecture**, not as a throwaway. We get something defensible in front of the client immediately, and a clean path to the full system when there's appetite and budget for it.

That's how I'd do it.
