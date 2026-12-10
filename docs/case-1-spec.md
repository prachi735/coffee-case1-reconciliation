# Case 1 spec: booked-order rule and memo outline

Dec 9, 2026 · @DEV

These choices are fixed before any Python is written, so the data cannot be tuned to a headline.

## Fixed parameters

The reporting month is November 2025, because Black Friday (28 Nov) and Cyber Monday (1 Dec) put heavy ad clicks right on the month boundary. That makes the date-basis difference large enough to matter.

| Parameter | Choice | Why |
| --- | --- | --- |
| Reporting month | 1–30 Nov 2025, store time zone America/New\_York | Peak clicks straddle month-end |
| Simulated conversion lag | Up to 14 days from click to order | Purchases may occur up to 14 days after a click. Each platform credits a purchase only if a qualifying interaction falls within its configured window, so an order on day 10 can earn Google credit after the Meta click has expired. The same eligibility rule applies to both reporting-date views |
| Attribution windows | Google: 30-day click, the default ([Google Ads Help](https://support.google.com/google-ads/answer/3123169)). Meta: 7-day click, 1-day view. Each held the same in both views | Keeps the as-reported and aligned views comparable |
| Export window | 18 Oct – 14 Dec 2025 | Exactly 14 boundary days on each side of November |
| Data cutoff | 23:59:59 on 14 Dec 2025, America/New\_York | Late conversions for 30 Nov clicks have landed |
| Google claims, as reported | Standard Conversions column, credited to click date | Google Ads Help: [click time vs conversion time](https://support.google.com/google-ads/answer/6270625) |
| Google claims, aligned | Conversions (by conv. time) column | Matches the order date |
| Meta claims, as reported | Insights API export with action\_report\_time=impression | Credits purchases to the ad interaction date ([Meta Insights API](https://developers.facebook.com/docs/marketing-api/reference/ad-campaign-group/insights/)) |
| Meta claims, aligned | Same export with action\_report\_time=conversion, same purchase metric and window | Matches the order date |
| Platform purchase definition | Google: one Purchase action. Meta: pixel Purchase event | One purchase action per platform keeps the claim sets comparable |
| Claim population (simulation assumption) | Each platform credits an order at most once, and every aligned November claim maps to an order recorded in November. For every credited order in Case 1, its conversion date equals its Shopify creation date in America/New\_York; the generator checks this per order before aggregating | Needed for the overlap bounds; a real client's exports would make the range conditional |
| Time zones | All sources in store time zone | Time-zone drift is deferred to a later release |

## Booked-order rule

Count each distinct, non-test Shopify order that is paid as of the cutoff, once, on its creation date in store time, if that date falls in November 2025. The one exception: an order cancelled within 24 hours of creation and before fulfilment is not booked. Later cancellations and refunds are shown on their own lines, not netted out of the count.

Exclusions are applied in this order, and each order is excluded once, under the first reason that matches: test order, then unpaid at the cutoff, then early cancellation.

| Order type | In the booked count? | Shown separately as |
| --- | --- | --- |
| Paid as of the cutoff, not a test | Yes | — |
| 1. Test order | No | Excluded: test orders |
| 2. Not paid as of the cutoff (pending, voided) | No | Excluded: unpaid |
| 3. Cancelled within 24 hours of creation and before fulfilment | No | Excluded: early cancellations |
| Cancelled later, by the cutoff | Yes | Later cancellations, as distinct orders |
| Refunded in full or in part, by the cutoff | Yes | Distinct refunded orders, plus total refund value |
| Same order ID appearing twice | Once | Not planted in this release |

N, the booked count, is the answer for finance. Platforms may still have claimed excluded orders, so the overlap calculation uses all orders recorded in November (S₀), not N.

## Memo outline

The memo is one page, and every number in it comes from the raw-to-aligned table. Square brackets mark the blanks the SQL fills.

1. **Headline.** "Google and Meta reported \[G₀ + M₀\] November purchases. Shopify recorded \[S₀\] November orders, of which \[N\] count as booked. Here is which number to report and what the gap does and does not tell you about budget."
2. **Blank 1: the number to report.** \[N\] booked orders, with \[later cancellations\] later-cancelled orders and \[refunded orders\] refunded orders worth \[refund value\] shown beside it.
3. **Raw-to-aligned table.** The raw gap compares claims with all recorded orders (S₀). The aligned gap compares them with booked orders (N).

   | Measure | As reported | After alignment |
   | --- | --: | --: |
   | Google purchase claims | \[G₀\] | \[G\] |
   | Meta purchase claims | \[M₀\] | \[M\] |
   | Shopify orders | \[S₀\] recorded | \[N\] booked |
   | Excess platform claims over orders | \[G₀ + M₀ − S₀\] | \[G + M − N\] |

   The SQL checks the arithmetic with one sign convention:

   | Quantity | Definition |
   | --- | --- |
   | Raw gap | G₀ + M₀ − S₀ |
   | Date-basis adjustment, X | (G + M) − (G₀ + M₀) |
   | Order-eligibility adjustment, Y | S₀ − N |
   | Reconciliation check | Aligned gap = raw gap + X + Y |
4. **Blank 2: what we can explain.** Moving both platforms to the conversion-date basis changes the gap by \[X\]. Applying finance's eligibility rule changes it by \[Y\]; excluding orders raises the gap because the comparison count falls. If X is zero, the memo reports that the net date-basis adjustment was zero. It says purchases crossed month-end in both directions only if the exports show both movements, because zero is also consistent with no movement.
5. **Blank 3: what we cannot resolve.** Among the \[S₀\] orders recorded in November, between \[L\] and \[U\] were claimed by both platforms. Both bounds are summed over days, using conversion-date claims and orders recorded that day: L = Σ max(0, gᵈ + mᵈ − sᵈ) and U = Σ min(gᵈ, mᵈ). A day with Google claims and no Meta claims contributes no possible overlap. The range holds under the claim-population assumption in the fixed parameters. If L equals U, the memo reports the single figure.
6. **Blank 4: the decision the client can defend.** "Report \[N\] as November booked orders. These exports do not establish how sales would change if spend moved between channels. Platform-level order claims would resolve overlap; a holdout would estimate incremental lift."
7. **Limits.** Simulated data, one month, two planted reporting differences.

**Why the overlap population matters.** Suppose Shopify records 710 orders and 700 are booked, and Google and Meta each claim 600 distinct orders covering all 710. Exactly 490 were claimed by both. Calculating against 700 would wrongly tell the client at least 500 overlapped. The 600 + 600 figures appear in the memo only as a labelled teaching example if the run gives different totals.

## Evidence for each conclusion

Each claim the memo might make is written down here with the export evidence it needs. A claim without that evidence stays out of the memo.

| Possible conclusion | Evidence that justifies it | Evidence that rules it out |
| --- | --- | --- |
| N is the number finance should report | Order ledger with status, test flag, and created, paid, cancelled and fulfilment timestamps | Order IDs repeat, or statuses change after the cutoff |
| The date basis changes the gap by X | November claims from both platforms on both the interaction-date and conversion-date basis | Either platform exported on one basis only |
| Finance's eligibility rule changes the gap by Y | Counts of orders excluded under each reason, applied in the stated order | Exclusion reasons overlap with no stated order |
| Overlap among recorded orders lies between L and U | Daily conversion-date claims for both platforms, daily recorded orders in the same time zone, and the documented claim-population assumption | A platform credits an order more than once, or claims orders outside the ledger |
| A single overlap figure | Order-level claims from both platforms, or daily bounds that meet (L = U) | Otherwise never stated |
| Budget should move between channels | Incremental results from a holdout or lift test | Only platform-reported conversions, which is the case here |

A GA4 transaction ID can show that a purchase event fired on an excluded order. It cannot show that Google or Meta credited that order.

## Second run and scoring

The second run keeps every analyst-facing export identical and changes only which compatible orders each platform claimed. If the memo's range covers the true overlap in both runs, the method claims only what the exports support.

1. **Run A.** Generate November and its boundary days with seed A. Record the hidden overlap from the key.
2. **Run B.** Reassign the hidden claims among compatible orders so the overlap differs, for example near L in one run and near U in the other. Then regenerate every analyst-facing export from the reassigned claims: daily campaign counts on both date bases, the order ledger and the purchase events. Never copy run A's files.
3. **Check before analysing.** Compare run B's regenerated exports with run A's file for file, and confirm the hidden overlaps differ. A match shows that two different hidden histories genuinely produce the same reports. If the daily counts force L = U, no reassignment is possible; report that result instead.
4. **Analyse blind.** Run the SQL on the exports and fill the memo. Because the exports match, one memo serves both runs.
5. **Freeze.** Commit the memo to the repo before opening either hidden key.
6. **Score the memo** against both keys:
   - Is N exactly the hidden count of booked orders?
   - Is X the true net effect of the date shift, and does aligned gap = raw gap + X + Y?
   - Does the true overlap fall between L and U in both runs?
   - Does any sentence claim more than the evidence table allows?
7. **Publish** the frozen memo, the score and any errors found together on 27 Dec. Errors are fixed in a dated note, not by editing the frozen memo.
