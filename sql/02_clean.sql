-- STEP 1B: clean the orders. One table per fix, so each can be checked alone.

-- Every spelling found in the raw data -> one official name.
-- An explicit list (not fuzzy matching): a new spelling makes checks.sql fail
-- instead of being guessed.
CREATE OR REPLACE TABLE city_map (spelling VARCHAR, city VARCHAR);
INSERT INTO city_map VALUES
  ('bengaluru', 'Bengaluru'), ('bangalore', 'Bengaluru'), ('blr', 'Bengaluru'),
  ('mumbai',    'Mumbai'),    ('bombay',    'Mumbai'),
  ('gurugram',  'Gurugram'),  ('gurgaon',   'Gurugram'),
  ('hyderabad', 'Hyderabad'), ('hyd',       'Hyderabad');

-- FIX 1 + 2: city spellings, and one clock (IST) for every row.
CREATE OR REPLACE TABLE orders_standard AS
SELECT
    o.order_id, o.customer_id, o.store_id, o.rider_id,
    m.city,
    -- 'Z' at the end means UTC. India is UTC + 5h30m.
    CASE WHEN o.created_at LIKE '%Z'
         THEN strptime(o.created_at, '%Y-%m-%dT%H:%M:%SZ') + INTERVAL 330 MINUTE
         ELSE strptime(o.created_at, '%Y-%m-%d %H:%M:%S')
    END                                      AS created_ist,
    o.source_system, o.status,
    CAST(o.gmv AS DECIMAL(12,2))             AS gmv,
    CAST(o.discount AS DECIMAL(12,2))        AS discount,
    CAST(o.delivery_fee AS DECIMAL(12,2))    AS delivery_fee,
    NULLIF(o.promo_code, '')                 AS promo_code,
    CAST(o.promised_minutes AS INTEGER)      AS promised_minutes,
    CAST(CAST(NULLIF(o.delivered_minutes, '') AS DOUBLE) AS INTEGER) AS delivered_minutes,
    CAST(o.is_test AS BOOLEAN)               AS is_test
FROM raw_orders o
LEFT JOIN city_map m ON m.spelling = lower(trim(o.city));

-- FIX 3: duplicates. Keep one row per order_id.
-- After fixes 1 + 2 the copies agree on every business column (see checks.sql),
-- so it does not matter which one we keep.
CREATE OR REPLACE TABLE orders_deduped AS
SELECT * FROM orders_standard
QUALIFY row_number() OVER (PARTITION BY order_id ORDER BY source_system) = 1;

-- FIX 4: refunds. They are separate negative rows ('O0000123-R'), not orders.
-- Link each one to its original order.
CREATE OR REPLACE TABLE refunds AS
SELECT
    order_id                             AS refund_id,
    regexp_replace(order_id, '-R$', '')  AS order_id,
    created_ist                          AS refunded_ist,
    -gmv                                 AS refund_amount
FROM orders_deduped
WHERE status = 'REFUNDED' AND NOT is_test;

-- FIX 5 + 6: drop test orders and cancelled orders, then attach refunds.
-- A refund belongs to the hour/city/week of its ORIGINAL order, not to the
-- moment the refund was processed.
CREATE OR REPLACE TABLE orders_clean AS
SELECT
    o.* EXCLUDE (is_test, status),
    COALESCE(r.refund_amount, 0)                             AS refund_amount,
    hour(o.created_ist)                                      AS hour_ist,
    hour(o.created_ist) < 4                                  AS is_night,
    o.created_ist >= TIMESTAMP '2026-09-28 00:00:00'         AS since_launch,
    datediff('day', DATE '2026-08-03', CAST(o.created_ist AS DATE)) // 7 + 1 AS week_no,
    e.experiment_group
FROM orders_deduped o
LEFT JOIN (SELECT order_id, sum(refund_amount) AS refund_amount
           FROM refunds GROUP BY order_id) r USING (order_id)
LEFT JOIN experiment e USING (customer_id)
WHERE o.status = 'DELIVERED' AND NOT o.is_test;
