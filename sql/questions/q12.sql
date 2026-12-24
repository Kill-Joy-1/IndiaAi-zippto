-- Q12. Night orders per ASSIGNED user in each group since launch, and % lift.
-- Divides by everyone assigned, including people who never ordered at night.
WITH g AS (
    SELECT e.experiment_group, count(DISTINCT e.customer_id) AS users, count(o.order_id) AS night_orders
    FROM experiment e
    LEFT JOIN order_margin o
      ON o.customer_id = e.customer_id AND o.is_night AND o.since_launch
    GROUP BY e.experiment_group),
r AS (
    SELECT max(night_orders / users) FILTER (WHERE experiment_group = 'free_delivery') AS free_delivery,
           max(night_orders / users) FILTER (WHERE experiment_group = 'control')       AS control
    FROM g)
SELECT round(free_delivery, 4) AS "free delivery", round(control, 4) AS control,
       round(100 * (free_delivery / control - 1), 2) AS "lift %"
FROM r;
