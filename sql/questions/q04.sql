-- Q4. Average order value (GMV) of night and of day orders since launch.
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS period,
       round(avg(gmv), 2) AS aov_inr
FROM order_margin WHERE since_launch GROUP BY is_night ORDER BY is_night DESC;
