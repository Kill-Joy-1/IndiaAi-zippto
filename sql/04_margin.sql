-- STEP 2A: contribution margin for every delivered order.
--
--   net revenue = 22% x (GMV - discount) + delivery fee
--   margin      = net revenue - rider - packaging - night store cost
--
-- All cost inputs are read from the files we were given, none are typed in here.

CREATE OR REPLACE TABLE rider_cost AS
SELECT * FROM read_csv('data/raw/cost_rider_by_hour.csv', header = true);

CREATE OR REPLACE TABLE cost_sheet AS
SELECT * FROM read_json('data/raw/cost_sheet.json');

-- Every night-enabled store pays for every night since launch, orders or not.
-- Building the full store x night grid means an empty night would still be charged.
CREATE OR REPLACE TABLE store_nights AS
WITH nights AS (
    SELECT CAST(d AS DATE) AS night
    FROM generate_series(TIMESTAMP '2026-09-28',
                         (SELECT max(CAST(created_ist AS DATE))::TIMESTAMP FROM orders_clean),
                         INTERVAL 1 DAY) t(d)),
orders AS (
    SELECT store_id, CAST(created_ist AS DATE) AS night, count(*) AS n
    FROM orders_clean WHERE is_night GROUP BY ALL)
SELECT s.store_id, s.city, n.night,
       COALESCE(o.n, 0)                                 AS night_orders,
       c.night_store_cost_per_store_per_night_inr       AS store_cost
FROM stores s
CROSS JOIN nights n
CROSS JOIN cost_sheet c
LEFT JOIN orders o ON o.store_id = s.store_id AND o.night = n.night
WHERE s.night_enabled;

CREATE OR REPLACE TABLE order_margin AS
SELECT
    o.*,
    CASE WHEN o.is_night       THEN '1. Night 00-04'
         WHEN o.hour_ist < 11  THEN '2. Morning 06-11'
         WHEN o.hour_ist < 17  THEN '3. Afternoon 11-17'
         WHEN o.hour_ist < 22  THEN '4. Evening 17-22'
         ELSE                       '5. Late 22-24' END      AS hour_band,
    c.gross_margin_on_goods * (o.gmv - o.discount) + o.delivery_fee AS net_revenue,
    r.rider_cost_per_order                                    AS rider_cost,
    c.packaging_cost_per_order                                AS packaging_cost,
    -- a store-night's 2,300 is shared equally by that store-night's orders
    COALESCE(sn.store_cost / sn.night_orders, 0)              AS store_cost,
    c.gross_margin_on_goods * (o.gmv - o.discount) + o.delivery_fee
      - r.rider_cost_per_order - c.packaging_cost_per_order   AS margin_before_store,
    c.gross_margin_on_goods * (o.gmv - o.discount) + o.delivery_fee
      - r.rider_cost_per_order - c.packaging_cost_per_order
      - COALESCE(sn.store_cost / sn.night_orders, 0)          AS margin
FROM orders_clean o
CROSS JOIN cost_sheet c
JOIN rider_cost r ON r.hour = o.hour_ist
LEFT JOIN store_nights sn
  ON o.is_night AND sn.store_id = o.store_id AND sn.night = CAST(o.created_ist AS DATE);
