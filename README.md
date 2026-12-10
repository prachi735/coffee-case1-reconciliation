# Coffee Brand Purchase Reconciliation (Case 1)

[![Verify Case 1 Reconciliation](https://github.com/prachi735/coffee-case1-reconciliation/actions/workflows/verify.yml/badge.svg)](https://github.com/prachi735/coffee-case1-reconciliation/actions/workflows/verify.yml)

**How should a direct-to-consumer retailer report November orders when Google Ads, Meta, and Shopify show different counts?**  
In November 2025 (`America/New_York`), Google Ads and Meta reported **946** purchases while Shopify recorded **909** orders—a modest **+37** raw gap. That headline gap hides two larger opposing effects: aligning reporting dates shifts platform claims down by **-49** (to **897**), while applying finance's booked-order eligibility exclusions shifts the benchmark down by **119** (to **790**), widening the aligned gap to **+107**.

## Key Findings

- **Number to report:** **790** booked orders (`$20,218.80` gross booked value), after sequentially excluding **21** test orders, **29** unpaid orders, and **69** early cancellations (within 24 elapsed hours and before fulfilment). **24** later cancellations and **69** refunded booked orders (`$1,635.00`) are disclosed separately, not netted out.
- **Date shift vs. eligibility exclusions:** Moving Google (`595` → `564`) and Meta (`351` → `333`) to conversion time reduces claims by **-49**; excluding non-booked orders reduces the Shopify comparison count by **119** (`909` → `790`), reconciling `+37 + (-49) + 119 = +107`.
- **GA4 first-party diagnostic:** GA4 captured **811** November purchase events against **880** paid orders (**92.2%** capture), with **37** blank `transaction_id` values and **774** matched orders (**690** booked, **20** test, **64** early cancellations)—confirming pixels fire on excluded orders while missing some valid ones.
- **Unidentifiable cross-platform overlap:** Daily aggregate exports cannot isolate order-level duplication; across the **909** recorded orders, feasible overlap lies in **[46, 331]**.

## Raw-to-Aligned Reconciliation Summary

| Measure | As Reported | After Alignment | Delta |
| --- | --: | --: | --: |
| Google purchase claims | `595` (click date) | `564` (conv. time) | `-31` |
| Meta purchase claims | `351` (impression time) | `333` (conv. time) | `-18` |
| **Combined platform claims** | **`946`** | **`897`** | **`-49` ($X$)** |
| **Shopify orders** | **`909` recorded** | **`790` booked** | **`-119` ($Y = +119$ on gap)** |
| **Excess claims over orders** | **`+37` (raw gap)** | **`+107` (aligned gap)** | **`+70` net (`-49 + 119`)** |

![November 2025 Purchase Reconciliation Waterfall](assets/reconciliation-waterfall.svg)

![November 2025 Daily Claims, Recorded Orders and Overlap Bounds](assets/daily-overlap-bounds.svg)

## Dual-History Proof: Why `[46, 331]` Is Defensible and Point Estimates Are Not

The synthetic generator (`generate.py`, seed `202511`) constructs **two distinct hidden attribution histories**—**Run A** (`overlap = 205`) and **Run B** (`overlap = 234`)—that produce **byte-for-byte identical** analyst CSVs across all five exports (`shopify_orders.csv`, `google_ads.csv`, `meta_impression.csv`, `meta_conversion.csv`, `ga4_purchase_events.csv`). Both true overlaps fall inside the SQLite-derived bounds `[46, 331]`, proving why aggregate daily exports justify the interval `[46, 331]` without ever supporting a single overlap number or channel-budget reallocation without a holdout test.

## Repository Artifacts

| Artifact | Purpose |
| --- | --- |
| [Client memo](report/client-memo.md) | Frozen one-page executive audit memo grounded strictly in the Evidence Table. |
| [Scoring notes](report/scoring-notes.md) | Post-freeze audit scoring the memo against Run A (`205`) and Run B (`234`) hidden keys and Evidence Table rules. |
| [Case 1 specification](docs/case-1-spec.md) | Frozen booked-order definition, attribution windows, memo outline, and Evidence Table. |
| [Data dictionary](docs/data-dictionary.md) | Grain, reporting rules, v1 simulation notes, and public platform documentation links. |
| [Portfolio roadmap](docs/roadmap.md) | Roadmap for Cases 1–3 and Case 1 v1.1 data-realism enhancements. |
| [Reconciliation SQL](sql/reconciliation.sql) | Core SQLite query with `Id` deduplication, recursive Nov date spine, and Meta purchase filtering. |
| [Memo metrics SQL](sql/memo_metrics.sql) | Standalone SQLite query computing all client-memo counts, exclusions, and USD totals. |
| [GA4 reconciliation SQL](sql/ga4_reconciliation.sql) | Standalone SQLite query reconciling `ga4_purchase_events.csv` against November NY order boundaries. |
| [Generator](generate.py) | Deterministic dual-history simulator producing Run A, Run B, and SHA-256 verification metadata. |
| [Verifier](verify.py) | Independent Python + SQLite verifier checking CSVs, SQL reconciliation, hidden keys, and `--manifest` hashes. |
| [Verification manifest](data/verification.json) | Seed `202511` metadata and SHA-256 checksums for all five committed analyst CSVs. |
| [Test suite](tests/test_reconciliation.py) | `unittest` suite covering SHA-256 hashes, all 3 SQL queries, edge cases, and end-to-end verification. |
| [CI workflow](.github/workflows/verify.yml) | GitHub Actions workflow testing Ubuntu (Python 3.11, 3.13) and Windows (Python 3.13). |

## Reproduce and Test

Requires Python 3.10+ (tested on 3.11 and 3.13) and SQLite 3.38+. On Windows, `requirements.txt` installs `tzdata` for `America/New_York`.

```sh
python -m pip install -r requirements.txt
python generate.py --out case1-output --seed 202511
python verify.py case1-output --manifest data/verification.json
python -m unittest discover -s tests -v
```

All transactions, identifiers, and campaign figures are fictional and generated deterministically from seed `202511`. See [public field references](docs/data-dictionary.md#public-field-references) for the underlying Shopify, Google Ads, Meta Insights, and GA4 schema definitions.
