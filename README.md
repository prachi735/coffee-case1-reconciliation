# Coffee Brand Purchase Reconciliation (Case 1)

[![Verify Case 1 Reconciliation](https://github.com/prachi735/coffee-case1-reconciliation/actions/workflows/verify.yml/badge.svg)](https://github.com/prachi735/coffee-case1-reconciliation/actions/workflows/verify.yml)

**How should a direct-to-consumer store report monthly orders when Google Ads, Meta, and Shopify disagree?**

In November 2025, Google Ads and Meta reported **946** purchases while Shopify recorded **909** orders—a small **+37** raw gap. That headline figure hides two larger opposing shifts:

1. **Aligning reporting dates lowers ad claims by 49** (from `946` to `897`)—leaving aligned platform claims **12 below** Shopify recorded orders.
2. **Applying finance's booked-order exclusions removes 119 non-booked orders** (`21` test orders, `29` unpaid checkouts, and `69` early cancellations within 24 hours and before fulfilment), reducing the Shopify benchmark from `909` to **790** and widening excess claims to **+107**.

## Bottom-Line Answer & Decision

- **Report `790` booked orders** (`$20,218.80` booked order value, after discounts and before refunds). **24** later cancellations and **69** refunded booked orders (`$1,635.00`) are disclosed on separate lines rather than netted out.
- **Distinct orders credited by ads:** Between **46** and **331** orders overlapped between Google and Meta—meaning between **566** and **851** distinct orders were credited by at least one platform (`897` aligned claims minus the overlap).
- **Budget decision:** Do not reallocate ad spend from daily platform exports alone. Request order-level platform claims to resolve cross-channel overlap, and run a holdout test to measure incremental lift.

![November 2025 Purchase Reconciliation Waterfall](assets/reconciliation-waterfall.svg)

## What I Would Do for Your Store

- **Create one finance-approved source of truth:** Reconcile Shopify, GA4, Google Ads, and Meta exports into an auditable booked-order and net-value ledger with explicit exclusion rules.
- **Isolate timing, eligibility, and tracking gaps:** Separate click/impression date-basis shifts from test/unpaid/early-cancel exclusions and pixel capture loss before leadership makes reporting or spend decisions.
- **Deliver repeatable SQL and automated checks:** Hand over standalone SQL queries, clear executive visuals, and a verification suite so your monthly close runs reproducibly.

## Raw-to-Aligned Reconciliation Summary

| Measure | As Reported | After Alignment | Change | Impact on Gap |
| --- | --: | --: | --: | --: |
| Google purchase claims | `595` (click date) | `564` (conv. time) | `-31` | `-31` |
| Meta purchase claims | `351` (impression time) | `333` (conv. time) | `-18` | `-18` |
| **Combined platform claims** | **`946`** | **`897`** | **`-49`** | **`-49`** |
| **Shopify orders** | **`909` recorded** | **`790` booked** | **`-119` orders** | **`+119`** |
| **Excess claims over orders** | **`+37` (raw gap)** | **`+107` (aligned gap)** | **`+70` net** | **`-49 + 119 = +70`** |

## First-Party GA4 Diagnostic & Daily Overlap Bounds

- **GA4 pixel capture (`92.2%`):** GA4 captured **811** November purchase events against **880** paid orders, with **37** blank `transaction_id` values and **774** matched orders (**690** booked, **20** test, and **64** early cancellations)—confirming first-party pixels miss ~7.8% of paid orders while firing on excluded checkouts.
- **Why overlap stays a range (`[46, 331]`):** Daily aggregate exports cannot identify order-level duplication. Evaluating daily bounds against all `909` recorded orders yields `[46, 331]` (a paid-orders sensitivity check against the `880` paid orders tightens the lower bound to `59`, noted in the memo appendix).

![November 2025 Daily Claims, Recorded Orders and Overlap Bounds](assets/daily-overlap-bounds.svg)

---

## Verification & Dual-History Proof

To prove that daily exports cannot justify a single overlap point estimate, the deterministic generator (`generate.py`, seed `202511`) builds **two distinct hidden attribution histories**—**Run A** (`overlap = 59`) and **Run B** (`overlap = 331`)—that produce **byte-for-byte identical** CSVs across all five analyst exports (`data/verification.json` SHA-256 checksums). That **272-order** swing spans nearly the full SQL-derived `[46, 331]` interval without changing a single byte visible to the analyst.

See [report/scoring-notes.md](report/scoring-notes.md) for the full hidden-key comparison, boundary flow decomposition (`+97` inflow, `-146` outflow), and the dated process note on the Case 1 freeze commit history (`7e185b4`).

## Repository Artifacts

| Artifact | Purpose |
| --- | --- |
| [Client memo](report/client-memo.md) | One-page executive audit memo grounded strictly in the Evidence Table, with technical appendix. |
| [Scoring notes](report/scoring-notes.md) | Post-freeze audit scoring the memo against Run A (`59`) and Run B (`331`) hidden keys and Evidence Table rules. |
| [Case 1 specification](docs/case-1-spec.md) | Booked-order definition, attribution windows, memo outline, and Evidence Table. |
| [Data dictionary](docs/data-dictionary.md) | Grain, reporting rules, v1 simulation notes, and public platform documentation links. |
| [Portfolio roadmap](docs/roadmap.md) | Schedule and scope for Cases 1–3 and Case 1 v1.1 data-realism enhancements. |
| [Shared SQL classification view](sql/order_classification.sql) | Shared `classified_orders` temp view for `Id` deduplication and sequential booked-order exclusions. |
| [Reconciliation SQL](sql/reconciliation.sql) | Core SQLite query with recursive Nov date spine, Meta purchase filtering, and overlap bounds. |
| [Memo metrics SQL](sql/memo_metrics.sql) | Standalone SQLite query computing all memo counts, exclusions, USD totals, and paid-order bound (`59`). |
| [Daily metrics SQL](sql/daily_metrics.sql) | Daily November SQLite query feeding the overlap-bounds chart and Black Friday diagnostics. |
| [GA4 reconciliation SQL](sql/ga4_reconciliation.sql) | Standalone SQLite query reconciling `ga4_purchase_events.csv` against November NY order boundaries. |
| [Chart renderer](render_charts.py) | SQL-driven SVG generator producing both charts in `assets/` with `--check` verification. |
| [Generator](generate.py) | Deterministic dual-history simulator producing Run A (`59`), Run B (`331`), and SHA-256 metadata. |
| [Verifier](verify.py) | Independent Python + SQLite verifier checking CSVs, SQL reconciliation, hidden keys, and `--manifest` hashes. |
| [Verification manifest](data/verification.json) | Seed `202511` metadata and SHA-256 checksums for all five committed analyst CSVs. |
| [Test suite](tests/test_reconciliation.py) | `unittest` suite covering SHA-256 hashes, all SQL queries, edge cases, chart parity, and end-to-end verification. |
| [CI workflow](.github/workflows/verify.yml) | GitHub Actions workflow testing Ubuntu (Python 3.11, 3.13) and Windows (Python 3.13). |

## Reproduce and Test

Requires Python 3.10+ (tested on 3.11 and 3.13) and SQLite 3.38+. On Windows, `requirements.txt` installs `tzdata` for `America/New_York`.

```sh
python -m pip install -r requirements.txt
python generate.py --out case1-output --seed 202511
python verify.py case1-output --manifest data/verification.json
python render_charts.py --check
python -m unittest discover -s tests -v
```

All transactions, identifiers, and campaign figures are fictional and generated deterministically from seed `202511`. See [public field references](docs/data-dictionary.md#public-field-references) for the underlying Shopify, Google Ads, Meta Insights, and GA4 schema definitions.
