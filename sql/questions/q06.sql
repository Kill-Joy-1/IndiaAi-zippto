-- Q6. Contribution margin per order, night and day, since launch.
-- Store cost comes from the store_nights grid, so empty store-nights are charged too.
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS period,
       round((sum(margin_before_store)
              - CASE WHEN is_night THEN (SELECT sum(store_cost) FROM store_nights) ELSE 0 END)
             / count(*), 2) AS margin_per_order_inr
FROM order_margin WHERE since_launch GROUP BY is_night ORDER BY is_night DESC;
