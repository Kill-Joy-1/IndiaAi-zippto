-- Q9. Refund rate (refunded GMV as % of GMV), night and day, since launch.
-- Refunds count against the period of the ORIGINAL order.
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS period,
       round(100.0 * sum(refund_amount) / sum(gmv), 2) AS refund_rate_pct
FROM order_margin WHERE since_launch GROUP BY is_night ORDER BY is_night DESC;
