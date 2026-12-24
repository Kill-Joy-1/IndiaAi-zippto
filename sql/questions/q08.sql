-- Q8. Night repeat rate: of customers with a night order since launch, % who placed 2 or more.
WITH per_customer AS (
    SELECT customer_id, count(*) AS n
    FROM order_margin WHERE since_launch AND is_night GROUP BY customer_id)
SELECT round(100.0 * count(*) FILTER (WHERE n >= 2) / count(*), 2) AS night_repeat_pct
FROM per_customer;
