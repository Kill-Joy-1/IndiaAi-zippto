-- STEP 3A: one row per ASSIGNED customer, because customers were randomised, not orders.
-- Customers who never ordered stay in, with zeros.
CREATE OR REPLACE TABLE exp_users AS
SELECT
    e.customer_id, e.experiment_group, c.city,
    datediff('day', c.signup_date, DATE '2026-09-28')                          AS tenure_days,
    -- before launch: used only to check that the groups started out alike
    count(o.order_id) FILTER (WHERE NOT o.since_launch)                        AS pre_orders,
    COALESCE(sum(o.gmv) FILTER (WHERE NOT o.since_launch), 0)::DOUBLE          AS pre_gmv,
    -- since launch
    count(o.order_id) FILTER (WHERE o.is_night)                                AS night_orders,
    COALESCE(sum(o.gmv) FILTER (WHERE o.is_night), 0)::DOUBLE                  AS night_gmv,
    COALESCE(sum(o.margin_before_store) FILTER (WHERE o.is_night), 0)::DOUBLE  AS night_margin,
    count(o.order_id) FILTER (WHERE o.since_launch AND NOT o.is_night)         AS day_orders,
    COALESCE(sum(o.margin_before_store) FILTER (WHERE o.since_launch), 0)::DOUBLE AS total_margin
FROM experiment e
JOIN customers c USING (customer_id)
LEFT JOIN order_margin o USING (customer_id)
GROUP BY ALL;

-- One row per assigned customer per week since launch (week 1 = launch week).
CREATE OR REPLACE TABLE exp_user_weeks AS
SELECT u.customer_id, u.experiment_group, w.week, count(o.order_id) AS night_orders
FROM exp_users u
CROSS JOIN range(1, 9) w(week)
LEFT JOIN order_margin o
  ON o.customer_id = u.customer_id AND o.is_night AND o.week_no - 8 = w.week
GROUP BY ALL;
