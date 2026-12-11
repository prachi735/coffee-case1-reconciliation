# Client Memo: November 2025 Purchase Reconciliation

**To:** Finance & Growth Leadership  
**Period:** 1–30 November 2025 (`America/New_York`, data cutoff 14 Dec 2025 23:59:59 EST)  
**Sources:** `shopify_orders.csv`, `google_ads.csv`, `meta_impression.csv`, `meta_conversion.csv`, `ga4_purchase_events.csv`

---

## 1. Headline

Google and Meta reported **946** November purchases. Shopify recorded **909** November orders, of which **790** count as booked. Here is which number to report and what the gap does and does not tell you about budget.

## 2. The Number to Report

Report **790 booked orders** (booked order value: **$20,218.80**, after discounts and before refunds) for November 2025. Under finance's sequential eligibility rule, **119** of the **909** recorded orders are excluded in strict order:

- **21** test orders (`Test = 1`)
- **29** unpaid orders as of the 14 Dec cutoff
- **69** early cancellations (paid, non-test orders cancelled within 24 elapsed hours of creation and prior to fulfilment)

Post-booking lifecycle events are disclosed alongside the booked count rather than netted out: **24** booked orders were cancelled after 24 hours or after fulfilment, and **69** booked orders received full or partial refunds totaling **$1,635.00** by the cutoff.

## 3. Raw-to-Aligned Reconciliation Table

| Measure | As reported | After alignment |
| --- | --: | --: |
| Google purchase claims | 595 | 564 |
| Meta purchase claims | 351 | 333 |
| **Combined platform claims** | **946** | **897** |
| **Shopify orders** | **909 recorded** | **790 booked** |
| **Excess platform claims over orders** | **+37** | **+107** |

Reconciliation check:

- **Raw gap:** `946 - 909 = +37`
- **Date-basis adjustment:** `-49` (Google `-31`; Meta `-18`)
- **Order-eligibility adjustment:** `+119` (removing 119 excluded orders lowers the Shopify comparison count from `909` to `790`, raising excess claims by `+119`)
- **Aligned gap:** `+37 - 49 + 119 = +107` (`897 - 790`)

## 4. What We Can Explain

The modest **+37** raw gap is misleading because it conceals two larger adjustments moving in opposite directions:

1. **Date-basis shift (-49):** Moving Google from click date to conversion date (`595` → `564`, `-31`) and Meta from impression time to conversion time (`351` → `333`, `-18`) lowers combined November claims by **49**. Before finance exclusions are applied, aligned platform claims (`897`) actually sit **12 below** Shopify recorded orders (`909`).
2. **Finance eligibility exclusions (+119):** Removing test, unpaid, and early-cancelled orders reduces the Shopify comparison count from `909` recorded orders to `790` booked orders. Because the comparison count falls by `119`, excess platform claims widen by **+119**, shifting from `-12` to **+107** aligned excess claims.

**First-party GA4 diagnostic (`ga4_purchase_events.csv`):** Inside the November New York window (`2025-11-01T00:00:00-04:00` to `2025-12-01T00:00:00-05:00`), GA4 captured **811** purchase events against **880** November paid orders (**92.2%** capture). Of those 811 events, **37** lack a `transaction_id` and **774** match November Shopify orders: **690** booked orders and **84** excluded paid orders (**20** test orders and **64** early cancellations). This confirms that first-party pixel firing misses ~7.8% of paid orders while also firing on test and early-cancelled orders—consistent with ad pixels claiming non-booked checkouts, though GA4 IDs alone cannot establish whether Google or Meta credited those specific orders.

## 5. What We Cannot Resolve

Among the **909** orders recorded in November, between **46** and **331** were claimed by both Google and Meta (an ambiguity width of **285** orders).[^1] Put another way, because Google and Meta made **897** aligned claims in total and between **46** and **331** overlapped, between **566** and **851** distinct orders were credited by at least one platform (`897` minus the overlap).

Even on Black Friday (28 Nov, `64` recorded orders and `62` combined claims), daily aggregate counts only constrain overlap to `[0, 18]`. Overlap is evaluated over all **909** recorded orders rather than the **790** booked orders because ad platforms can claim paid orders later excluded by finance. This range holds under the documented claim-population assumption (at most one claim per platform per order, and every aligned November claim corresponds to a November recorded order on the same local day).

## 6. The Decision You Can Defend

> Report **790** as November booked orders. These exports do not establish how sales would change if spend moved between channels. Platform-level order claims would resolve overlap; a holdout would estimate incremental lift.

## 7. Limits

- **Simulated, single-month scope:** One-month synthetic DTC coffee dataset (November 2025 in `America/New_York`, cutoff 14 Dec 2025) isolating two planted reporting differences (date basis and cross-platform overlap), evaluated alongside finance's booked-order rule on the Shopify ledger.
- **Count-only exports:** Daily campaign-level ad exports cannot yield a point estimate of cross-platform overlap, and attribution claims measure post-click/view association rather than causal incrementality.

---

## Appendix: Formulas, Sensitivity & Freeze Note

**Symbolic reconciliation identity:** Let $G_0 = 595$ and $M_0 = 351$ be as-reported Google and Meta claims, $G = 564$ and $M = 333$ be conversion-date claims, $S_0 = 909$ be recorded orders, and $N = 790$ be booked orders:

- $\text{Raw gap} = G_0 + M_0 - S_0 = +37$
- $\text{Date-basis adjustment } X = (G + M) - (G_0 + M_0) = -49$
- $\text{Order-eligibility adjustment } Y = S_0 - N = +119$
- $\text{Aligned gap} = \text{Raw gap} + X + Y = +107 = G + M - N$

**Daily overlap bounds:** Using daily conversion-date claims ($g_d, m_d$) and daily recorded orders ($s_d$) in `America/New_York` for Nov 1–30:

$$L = \sum_{d=1}^{30} \max(0,\, g_d + m_d - s_d) = 46, \qquad U = \sum_{d=1}^{30} \min(g_d, m_d) = 331$$

[^1]: **Paid-orders sensitivity:** Evaluating the daily lower bound against daily **paid** orders (`880` across November) instead of all **909** recorded orders tightens the lower bound from **46** to **59** (`paid_overlap_lower = 59` in `sql/memo_metrics.sql`), while leaving the upper bound unchanged at **331**. We retain `[46, 331]` as the headline interval following the Case 1 specification because live ad pixels can fire on pending checkouts.

**Dated process note (11 Dec 2026):** In Case 1, this memo, `report/scoring-notes.md`, and `generate.py` landed together in the initial repository commit (`7e185b4`) without a prior commit or tag freezing the memo first. See [report/scoring-notes.md](scoring-notes.md) for the full freeze audit note.
