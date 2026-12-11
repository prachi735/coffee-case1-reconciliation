-- Prerequisite: run sql/order_classification.sql to define the classified_orders view.
WITH RECURSIVE dates(day) AS (
    SELECT '2025-11-01'
    UNION ALL
    SELECT date(day, '+1 day')
    FROM dates
    WHERE day < '2025-11-30'
), ledger AS (
    SELECT
        day,
        count(*) AS recorded,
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
        COALESCE(l.booked, 0) AS booked,
        COALESCE(g.g0, 0) AS g0,
        COALESCE(g.g, 0) AS g,
        COALESCE(m0.m0, 0) AS m0,
        COALESCE(m.m, 0) AS m
    FROM dates d
    LEFT JOIN ledger l ON l.day = d.day
    LEFT JOIN g ON g.day = d.day
    LEFT JOIN m0 ON m0.day = d.day
    LEFT JOIN m ON m.day = d.day
)
SELECT
    COALESCE(sum(recorded), 0) AS recorded_orders,
    COALESCE(sum(booked), 0) AS booked_orders,
    COALESCE(sum(g0 + m0 - recorded), 0) AS raw_gap,
    COALESCE(sum(g + m - booked), 0) AS aligned_gap,
    COALESCE(sum(g + m - g0 - m0), 0) AS date_adjustment_x,
    COALESCE(sum(recorded - booked), 0) AS eligibility_adjustment_y,
    COALESCE(sum(max(0, g + m - recorded)), 0) AS overlap_lower,
    COALESCE(sum(min(g, m)), 0) AS overlap_upper
FROM daily;
