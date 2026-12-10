WITH dedup_orders AS (
    SELECT
        Id,
        "Created at",
        Test,
        "Paid at",
        "Cancelled at",
        "Fulfilled at",
        ROW_NUMBER() OVER (
            PARTITION BY Id
            ORDER BY "Created at" DESC, "Paid at" DESC, "Cancelled at" DESC, "Fulfilled at" DESC
        ) AS rn
    FROM orders
), nov_orders AS (
    SELECT
        Id,
        "Paid at",
        CASE
            WHEN Test = '1' THEN 'test'
            WHEN "Paid at" = '' THEN 'unpaid'
            WHEN "Cancelled at" <> ''
                 AND unixepoch("Cancelled at") - unixepoch("Created at") <= 86400
                 AND ("Fulfilled at" = '' OR unixepoch("Cancelled at") < unixepoch("Fulfilled at"))
                THEN 'early_cancellation'
            ELSE 'booked'
        END AS status_bucket
    FROM dedup_orders
    WHERE rn = 1
      AND substr("Created at", 1, 10) BETWEEN '2025-11-01' AND '2025-11-30'
), ga4_nov AS (
    SELECT transaction_id
    FROM ga4
    WHERE event_name = 'purchase'
      AND CAST(event_timestamp AS INTEGER) >= unixepoch('2025-11-01 04:00:00') * 1000000
      AND CAST(event_timestamp AS INTEGER) < unixepoch('2025-12-01 05:00:00') * 1000000
)
SELECT
    (SELECT count(*) FROM nov_orders) AS nov_recorded,
    (SELECT count(*) FROM nov_orders WHERE "Paid at" <> '') AS nov_paid,
    (SELECT count(*) FROM nov_orders WHERE status_bucket = 'booked') AS nov_booked,
    (SELECT count(*) FROM nov_orders WHERE "Paid at" <> '' AND status_bucket <> 'booked') AS nov_paid_excluded,
    (SELECT count(*) FROM ga4_nov) AS ga4_nov_ny_events,
    (SELECT count(*) FROM ga4_nov WHERE transaction_id = '') AS ga4_nov_blank_id,
    COALESCE(count(o.Id), 0) AS ga4_matched_nov,
    COALESCE(sum(CASE WHEN o.status_bucket = 'booked' THEN 1 ELSE 0 END), 0) AS ga4_matched_booked,
    COALESCE(sum(CASE WHEN o.status_bucket <> 'booked' THEN 1 ELSE 0 END), 0) AS ga4_matched_excluded,
    COALESCE(sum(CASE WHEN o.status_bucket = 'test' THEN 1 ELSE 0 END), 0) AS ga4_matched_test,
    COALESCE(sum(CASE WHEN o.status_bucket = 'early_cancellation' THEN 1 ELSE 0 END), 0) AS ga4_matched_early_cancel
FROM ga4_nov g
LEFT JOIN nov_orders o
    ON o.Id = g.transaction_id
   AND g.transaction_id <> '';
