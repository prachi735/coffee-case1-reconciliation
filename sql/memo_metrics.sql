WITH RECURSIVE dates(day) AS (
    SELECT '2025-11-01'
    UNION ALL
    SELECT date(day, '+1 day')
    FROM dates
    WHERE day < '2025-11-30'
), dedup_orders AS (
    SELECT
        Id,
        "Created at",
        Test,
        "Paid at",
        "Cancelled at",
        "Fulfilled at",
        Total,
        "Refunded Amount",
        ROW_NUMBER() OVER (
            PARTITION BY Id
            ORDER BY "Created at" DESC, "Paid at" DESC, "Cancelled at" DESC, "Fulfilled at" DESC
        ) AS rn
    FROM orders
), classified_orders AS (
    SELECT
        Id,
        substr("Created at", 1, 10) AS day,
        "Cancelled at",
        CAST(ROUND(CAST(Total AS REAL) * 100) AS INTEGER) AS total_cents,
        CAST(ROUND(CAST("Refunded Amount" AS REAL) * 100) AS INTEGER) AS refund_cents,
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
), ledger_daily AS (
    SELECT
        day,
        count(*) AS recorded,
        sum(CASE WHEN status_bucket = 'booked' THEN 1 ELSE 0 END) AS booked,
        sum(CASE WHEN status_bucket = 'test' THEN 1 ELSE 0 END) AS excluded_test,
        sum(CASE WHEN status_bucket = 'unpaid' THEN 1 ELSE 0 END) AS excluded_unpaid,
        sum(CASE WHEN status_bucket = 'early_cancellation' THEN 1 ELSE 0 END) AS excluded_early_cancel,
        sum(CASE WHEN status_bucket = 'booked' AND "Cancelled at" <> '' THEN 1 ELSE 0 END) AS later_cancelled_booked,
        sum(CASE WHEN status_bucket = 'booked' AND refund_cents > 0 THEN 1 ELSE 0 END) AS refunded_booked_orders,
        sum(CASE WHEN status_bucket = 'booked' THEN refund_cents ELSE 0 END) AS refunded_booked_cents,
        sum(CASE WHEN status_bucket = 'booked' THEN total_cents ELSE 0 END) AS gross_booked_cents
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
        COALESCE(l.excluded_test, 0) AS excluded_test,
        COALESCE(l.excluded_unpaid, 0) AS excluded_unpaid,
        COALESCE(l.excluded_early_cancel, 0) AS excluded_early_cancel,
        COALESCE(l.later_cancelled_booked, 0) AS later_cancelled_booked,
        COALESCE(l.refunded_booked_orders, 0) AS refunded_booked_orders,
        COALESCE(l.refunded_booked_cents, 0) AS refunded_booked_cents,
        COALESCE(l.gross_booked_cents, 0) AS gross_booked_cents,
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
    COALESCE(sum(recorded), 0) AS recorded_orders,
    COALESCE(sum(booked), 0) AS booked_orders,
    COALESCE(sum(excluded_test), 0) AS excluded_test,
    COALESCE(sum(excluded_unpaid), 0) AS excluded_unpaid,
    COALESCE(sum(excluded_early_cancel), 0) AS excluded_early_cancel,
    COALESCE(sum(later_cancelled_booked), 0) AS later_cancelled_booked,
    COALESCE(sum(refunded_booked_orders), 0) AS refunded_booked_orders,
    printf('%.2f', COALESCE(sum(refunded_booked_cents), 0) / 100.0) AS refunded_booked_usd,
    printf('%.2f', COALESCE(sum(gross_booked_cents), 0) / 100.0) AS gross_booked_usd,
    COALESCE(sum(g0), 0) AS google_as_reported,
    COALESCE(sum(g), 0) AS google_aligned,
    COALESCE(sum(m0), 0) AS meta_as_reported,
    COALESCE(sum(m), 0) AS meta_aligned,
    COALESCE(sum(g0 + m0 - recorded), 0) AS raw_gap,
    COALESCE(sum(g + m - g0 - m0), 0) AS date_adjustment_x,
    COALESCE(sum(recorded - booked), 0) AS eligibility_adjustment_y,
    COALESCE(sum(g + m - booked), 0) AS aligned_gap,
    COALESCE(sum(max(0, g + m - recorded)), 0) AS overlap_lower,
    COALESCE(sum(min(g, m)), 0) AS overlap_upper
FROM daily;
