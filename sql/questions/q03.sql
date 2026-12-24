-- Q3. Share of orders since launch that are night orders (%).
SELECT round(100.0 * count(*) FILTER (WHERE is_night) / count(*), 2) AS night_share_pct
FROM order_margin WHERE since_launch;
