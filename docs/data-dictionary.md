# Data dictionary

| File | Grain and interpretation |
| --- | --- |
| shopify_orders.csv | One row per recorded order, including test and unpaid orders. Timestamps have a local UTC offset. Paid at records captured payment even if later refunded. Test is 0 or 1. Refunded Amount is cumulative through the cutoff. Synthetic operational fields include Test, Customer ID, Fulfilled at and Refunded at. |
| google_ads.csv | One row per campaign and day. Conversions uses the click date and Conversions (by conv. time) uses the purchase date. Both count the same purchase action under the same settings. |
| meta_impression.csv | One row per campaign and day with the pixel purchase action flattened into action_type and value. Dates use impression reporting time. |
| meta_conversion.csv | The same purchase metric and attribution settings, using conversion reporting time. |
| ga4_purchase_events.csv | One row per captured first-party purchase event. event_timestamp is UTC microseconds, transaction_id can be blank, and value is USD after discount. Missing rows or IDs represent incomplete capture. |

These are simplified CSV projections of documented fields for a training exercise. They are not live API responses. Each order contains a single coffee bag or replenishment pack. All orders, identities, volumes, prices and matching rates are fictional. For this count-only exercise, a click and its associated impression occur on the same local day. A credited conversion occurs at payment on the order's local creation day. Only eligible interactions that match the purchase receive credit. A click can precede the first exported date, and a purchase or lifecycle event after the cutoff is absent from the snapshot.

Note on v1 simulation simplifications: orders are generated in evening local hours (18:00–21:59 `America/New_York`), ad touches occur in daytime local hours (09:00–16:59), and fulfillment, late-cancellation, and refund lifecycle timestamps use integer-day offsets. These simplifications preserve same-day creation/payment invariants so every aligned claim maps cleanly to an order's local creation date.

## Reporting rules

- Use all distinct November order IDs for the recorded population. Apply finance's exclusions in order: test, unpaid by cutoff, then cancellation within 24 elapsed hours of creation and before fulfilment (including orders never fulfilled). Count the remaining orders once. Show booked orders later cancelled or refunded separately; the two flags can overlap.
- Use purchase-date reports and all recorded orders for the daily overlap bounds. The exercise guarantees at most one claim per platform per order and checks the purchase and creation dates for every credited order before summing. Claims are comparable within each local calendar day.
- Purchase lag is capped at 14 days. Attribution eligibility uses a 30-day Google click window and Meta windows of seven days after a click or one day after a view. The renderer changes the reporting date without changing eligibility.
- New York time applies throughout, including the daylight-saving transition. The data cutoff is 23:59:59 on 14 December 2025.
- Compute the net date-basis and finance-eligibility adjustments independently. The raw gap plus those signed adjustments must equal the aligned gap. A zero net adjustment alone gives no count of movements in either direction.

## Public field references

- [Google Ads conversion reporting](https://support.google.com/google-ads/answer/6270625)
- [Google Ads conversion windows](https://support.google.com/google-ads/answer/3123169)
- [Meta Ads Insights reference](https://developers.facebook.com/docs/marketing-api/reference/ad-campaign-group/insights/)
- [Shopify order export fields](https://help.shopify.com/en/manual/fulfillment/managing-orders/exporting-orders)
- [GA4 ecommerce events](https://developers.google.com/analytics/devguides/collection/ga4/ecommerce)