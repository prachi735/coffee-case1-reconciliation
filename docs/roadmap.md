# Analytics Portfolio Roadmap: Coffee DTC Series

This repository implements **Case 1** of a three-part analytics engineering and marketing-measurement series built around a simulated direct-to-consumer coffee brand. Each case isolates a concrete finance or growth-measurement decision under explicit, auditable data contracts.

## Case Sequence

| Case | Title | Status | Core Question & Deliverables |
| --- | --- | --- | --- |
| **Case 1** | **Purchase Reconciliation Audit** | **Complete** | Why do Google Ads (`595`), Meta (`351`), and Shopify (`909` recorded / `790` booked) disagree in November 2025? Reconciles date-basis shift (`-49`), finance eligibility exclusions (`+119`), and GA4 first-party capture (`92.2%`), while bounding cross-platform overlap (`[46, 331]`) via dual-history verification. |
| **Case 2** | **90-Day Payback & Cohort Economics** | Planned | When do customer acquisition cohorts reach contribution-margin payback after discounts, shipping, COGS, and post-purchase refunds? Builds a cohort ledger, retention curves, and LTV:CAC sensitivity tables grounded in order-level margin rules rather than platform ROAS. |
| **Case 3** | **Marketing Mix Modeling vs. Ground-Truth Benchmark** | Planned | How closely do Bayesian/regularized MMM spend elasticities recover true incremental lift when evaluated against a known synthetic data-generating process and simulated geo-holdout experiments? Quantifies bias from adstock misspecification, seasonality, and collinearity. |

## Case 1 v1.1 Data-Realism Enhancements

The frozen v1 dataset enforces strict count-only invariants (same-day order creation and payment, daytime ad touches, evening orders, and shared store time zone) so the daily overlap bounds hold unconditionally. Planned v1.1 enhancements relax those simplifications while preserving deterministic seeding:

- **Jittered 24-hour timestamps:** Replace fixed daytime-touch and evening-order windows with continuous 24-hour distributions, allowing creation-to-payment lag across midnight and testing conditional overlap bounds when conversion dates diverge from order creation dates.
- **Campaign renames & structure churn:** Introduce mid-month campaign renames and paused/split ad sets so reconciliation queries must aggregate cleanly by stable campaign IDs or standardized naming maps rather than raw campaign strings alone.
- **Multi-timezone drift:** Simulate ad-account reporting in UTC or `America/Los_Angeles` against a store ledger in `America/New_York`, adding an explicit timezone-alignment step before computing daily bounds and month-end boundary shifts.
