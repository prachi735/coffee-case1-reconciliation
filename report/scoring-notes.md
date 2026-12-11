# Post-Freeze Scoring Notes: Case 1 Audit

**Evaluated Memo:** [client-memo.md](client-memo.md)  
**Verification Manifest:** [data/verification.json](../data/verification.json) (seed `202511`)  
**Ground-Truth Keys:** `answer_keys/A/truth.json` and `answer_keys/B/truth.json` (generated from seed `202511`)

> **Dated process note (11 Dec 2026):** In Case 1, `report/client-memo.md`, `report/scoring-notes.md`, and `generate.py` (which writes `answer_keys/` alongside `analyst/`) landed together in the initial commit (`7e185b4`) without a prior commit or tag freezing the memo first. As a result, blind freezing before inspecting `truth.json` is not independently verifiable in git history for Case 1; from Case 2 onward, the memo will be committed and tagged before the answer keys are generated or opened. Ahead of the 27 Dec 2026 publication date, Run A and Run B were widened from `(205, 234)` to `(59, 331)` while keeping all five analyst CSVs byte-identical.

---

## 1. Metric Reconciliation Against Both Hidden Keys

Both simulated histories (**Run A** and **Run B**) produce byte-identical analyst CSVs in `data/analyst/` while assigning different sets of compatible orders to Google and Meta. Scoring the SQL outputs and memo numbers against both keys:

| Metric | Memo / SQL | Run A (`truth.json`) | Run B (`truth.json`) | Status |
| --- | --: | --: | --: | --- |
| Recorded orders ($S_0$) | `909` | `909` | `909` | Exact match |
| Booked orders ($N$) | `790` | `790` | `790` | Exact match |
| Excluded — test | `21` | `21` | `21` | Exact match |
| Excluded — unpaid | `29` | `29` | `29` | Exact match |
| Excluded — early cancellation | `69` | `69` | `69` | Exact match |
| Eligibility adjustment ($Y$) | `+119` | `119` | `119` | Exact match |
| Booked later cancellations | `24` | `24` | `24` | Exact match |
| Booked refunded orders | `69` | `69` | `69` | Exact match |
| Booked refunded USD | `$1,635.00` | `$1,635.00` | `$1,635.00` | Exact match |
| Aligned Google claims ($G$) | `564` | `564` | `564` | Exact match |
| Aligned Meta claims ($M$) | `333` | `333` | `333` | Exact match |
| Date-basis adjustment ($X$) | `-49` | `-49` (`in=97`, `out=146`) | `-49` (`in=97`, `out=146`) | Exact match |
| Reconciliation check ($\text{Raw} + X + Y$) | `+37 + (-49) + 119 = +107` | Reconciles | Reconciles | Exact match |
| Daily overlap lower bound ($L$) | `46` (paid-only: `59`) | `46` | `46` | Exact match |
| Daily overlap upper bound ($U$) | `331` | `331` | `331` | Exact match |
| **True hidden overlap** | **Bounded in `[46, 331]`** | **`59`** | **`331`** | **Pass (272-order spread inside `[46, 331]`)** |

**Boundary flow decomposition (`X = -49`):** Opening the hidden keys confirms that `97` November conversions originated from October clicks/impressions (`boundary_in = 97`), while `146` November clicks/impressions converted in December (`boundary_out = 146`), yielding the exact net shift `97 - 146 = -49`. As required by the blind-analysis rules, neither `report/client-memo.md` nor `assets/reconciliation-waterfall.svg` exposes those hidden-key flows; only the net `-49` shift observable from the analyst CSVs is shown to the client.

**Paid-orders lower bound (`59`):** `sql/memo_metrics.sql` also computes `paid_overlap_lower = 59` using the `880` November paid orders as the daily denominator. That matches Run A's exact hidden overlap (`59`), showing that Run A sits at the tightest paid-order minimum while Run B sits at the daily upper bound (`331`).

## 2. Dual-History Byte-Identical Export Verification

SHA-256 checksums of all five analyst CSVs match `data/verification.json` identically across Run A, Run B, and the committed `data/analyst/` files:

| File | Committed SHA-256 (`data/verification.json`) | Run A == Run B |
| --- | --- | --- |
| `ga4_purchase_events.csv` | `7afc34b6f208be7e63933e83eaf3c3ec0288f6f1c9388a6c604fb69c2ee2e5c9` | Identical |
| `google_ads.csv` | `d52502123499473db1d8f66fc273115709c624dd2daddd15607975c6c52923cd` | Identical |
| `meta_conversion.csv` | `69e470dccd34e1795ad72206faf4331245f821505d39bd97b62992fc76edd40e` | Identical |
| `meta_impression.csv` | `a8d5d1d6670610263e81d1ae7cc9ae37f04abc4006819f71fcc7f478f85e72cd` | Identical |
| `shopify_orders.csv` | `c006e5b43e27180ed6ad16faec8cad61f74d78eb1790859874ea0a66a7297ada` | Identical |

Because two genuinely distinct overlap histories (**59** in Run A vs. **331** in Run B—a **272-order** spread spanning nearly the full feasible interval) generate byte-for-byte identical analyst exports, any point estimate of overlap inferred from the exports alone is unidentifiable; only `[46, 331]` is defensible.

## 3. Line-by-Line Evidence Table Compliance Check

| Spec Conclusion | Required Evidence (`docs/case-1-spec.md`) | Memo Compliance |
| --- | --- | --- |
| `790` is the number finance should report | Distinct order IDs, test flag, created/paid/cancelled/fulfilled timestamps | **Pass.** Computed from `shopify_orders.csv` with sequential exclusion order; later cancellations (`24`) and refunds (`69` / `$1,635.00`) shown separately. |
| Date basis changes the gap by `-49` | Both interaction-date and conversion-date November claims from Google and Meta | **Pass.** Reported net `-49` (`-31` Google, `-18` Meta) without guessing hidden `boundary_in`/`boundary_out` counts. |
| Eligibility rule changes the gap by `+119` | Sequential exclusion counts (`21` test, `29` unpaid, `69` early cancel) | **Pass.** Disclosed in exact priority order (`21 + 29 + 69 = 119`). |
| Overlap among recorded orders lies in `[46, 331]` | Daily conversion-date claims, daily recorded orders (`909`), claim-population assumption | **Pass.** Evaluated on `S0 = 909` (not `N = 790`), translated into `566–851` distinct credited orders, with paid-order sensitivity (`59`) noted in footnote. |
| A single overlap figure | Order-level claims or `L = U` | **Pass.** No point estimate claimed; width `285` acknowledged. |
| GA4 purchase events on excluded orders | `ga4_purchase_events.csv` joined to `shopify_orders.csv` by `transaction_id` | **Pass.** Reports `811` events (`92.2%` of `880` paid), `37` blank IDs, `774` matched (`690` booked, `20` test, `64` early cancel), and explicitly notes GA4 does not prove ad-platform credit. |
| Budget should move between channels | Holdout or lift test | **Pass.** Explicitly ruled out; recommends holdout for incremental lift and platform-level order IDs for overlap. |
