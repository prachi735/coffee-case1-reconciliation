-- Shared order deduplication and booked-order classification view.
-- Uses only the six core lifecycle columns so it runs against both minimal
-- test tables and full shopify_orders.csv exports.
CREATE TEMP VIEW IF NOT EXISTS classified_orders AS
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
)
SELECT
    Id,
    substr("Created at", 1, 10) AS day,
    "Created at",
    Test,
    "Paid at",
    "Cancelled at",
    "Fulfilled at",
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
WHERE rn = 1;
