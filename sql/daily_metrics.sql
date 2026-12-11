-- Prerequisite: run sql/order_classification.sql to define the classified_orders view.
WITH RECURSIVE dates(day) AS (
    SELECT '2025-11-01'
    UNION ALL
    SELECT date(day, '+1 day')
    FROM dates
    WHERE day < '2025-11-30'
), ledger_daily AS (
    SELECT
        day,
        count(*) AS recorded,
        sum(CASE WHEN "Paid at" <> '' THEN 1 ELSE 0 END) AS paid,
        sum(CASE WHEN status_bucket = 'booked' THEN 1 ELSE 0 END) AS booked
    FROM classified_orders
    GROUP BY day
), g AS (
    SELECT
        Day AS day,
        sum(CAST(Conversions AS INTEGER)) AS g0,
        sum(CAST("Conversions (by conv. time)" AS INTEGER)) AS g
    FROM google
    GROUP BY Day
), m0 AS (
    SELECT
        date_start AS day,
        sum(CAST(value AS INTEGER)) AS m0
    FROM impressions
    WHERE action_type = 'offsite_conversion.fb_pixel_purchase'
    GROUP BY date_start
), m AS (
    SELECT
        date_start AS day,
        sum(CAST(value AS INTEGER)) AS m
    FROM conversions
    WHERE action_type = 'offsite_conversion.fb_pixel_purchase'
    GROUP BY date_start
), daily AS (
    SELECT
        d.day,
        COALESCE(l.recorded, 0) AS recorded,
        COALESCE(l.paid, 0) AS paid,
        COALESCE(l.booked, 0) AS booked,
        COALESCE(g.g0, 0) AS g0,
        COALESCE(g.g, 0) AS g,
        COALESCE(m0.m0, 0) AS m0,
        COALESCE(m.m, 0) AS m
    FROM dates d
    LEFT JOIN ledger_daily l ON l.day = d.day
    LEFT JOIN g ON g.day = d.day
    LEFT JOIN m0 ON m0.day = d.day
    LEFT JOIN m ON m.day = d.day
)
SELECT
    day,
    recorded,
    paid,
    booked,
    g0,
    g,
    m0,
    m,
    g + m AS combined_claims,
    max(0, g + m - recorded) AS overlap_lower,
    max(0, g + m - paid) AS paid_overlap_lower,
    min(g, m) AS overlap_upper
FROM daily
ORDER BY day;
