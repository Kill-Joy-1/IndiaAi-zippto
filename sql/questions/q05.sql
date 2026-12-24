-- Q5. On-time % (delivered within the promised minutes), night and day, since launch.
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS period,
       round(100.0 * count(*) FILTER (WHERE delivered_minutes <= promised_minutes) / count(*), 2) AS on_time_pct
FROM order_margin WHERE since_launch GROUP BY is_night ORDER BY is_night DESC;
