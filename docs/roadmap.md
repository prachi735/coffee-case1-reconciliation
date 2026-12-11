# Analytics Portfolio Roadmap: Coffee DTC Series

This repository implements **Case 1** of a three-part analytics engineering and marketing-measurement series built around a simulated direct-to-consumer coffee brand. Each case isolates a concrete finance or growth-measurement decision under explicit, auditable data contracts.

## Case Sequence

| Case | Title | Status | Core Question & Deliverables |
| --- | --- | --- | --- |
| **Case 1** | **Purchase Reconciliation Audit** | **Scheduled: publishes 27 Dec 2026** | Reconciles November 2025 Google Ads (`595`), Meta (`351`), and Shopify (`909` recorded / `790` booked) orders across date-basis shift (`-49`), finance eligibility exclusions (`+119`), and GA4 first-party capture (`92.2%`), while bounding cross-platform overlap (`[46, 331]`) via dual-history verification (`59` vs. `331`). |
| **Case 2** | **90-Day Payback by Acquisition Channel** | **Planned: 24 Jan 2027** | Asks whether each channel's new customers earn back their allocated acquisition spend within 90 days. Shows spend, cumulative contribution, and how far each channel is above or below spend—with channel rows summing to the blended total, unallocated spend kept visible, and customers whose channel or history is unknown flagged rather than forced into a channel. |
| **Case 3** | **Scoring a Budget Shift with MMM** | **Planned: Feb 2027** | Runs MMM on the public Heusch 2026 generator to predict the revenue effect of a held-out budget move (for example, shifting 10% of prospecting spend between channels with total spend fixed), freezing that prediction before the reveal. Detailed design comes in February. |

## Case 1 v1.1 Data-Realism Enhancements

The frozen v1 dataset enforces strict count-only invariants (same-day order creation and payment, daytime ad touches, evening orders, and shared store time zone) so the daily overlap bounds hold unconditionally. Planned v1.1 enhancements relax those simplifications while preserving deterministic seeding:

- **Jittered 24-hour timestamps:** Replace fixed daytime-touch and evening-order windows with continuous 24-hour distributions, allowing creation-to-payment lag across midnight and testing conditional overlap bounds when conversion dates diverge from order creation dates.
- **Campaign renames & structure churn:** Introduce mid-month campaign renames and paused/split ad sets so reconciliation queries must aggregate cleanly by stable campaign IDs or standardized naming maps rather than raw campaign strings alone.
- **Multi-timezone drift:** Simulate ad-account reporting in UTC or `America/Los_Angeles` against a store ledger in `America/New_York`, adding an explicit timezone-alignment step before computing daily bounds and month-end boundary shifts.
