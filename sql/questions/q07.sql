-- Q7. Which city has the most negative contribution margin per night order?
WITH cost AS (SELECT city, sum(store_cost) AS store_cost FROM store_nights GROUP BY city)
SELECT o.city,
       round((sum(o.margin_before_store) - any_value(c.store_cost)) / count(*), 2) AS margin_per_night_order_inr
FROM order_margin o JOIN cost c USING (city)
WHERE o.is_night AND o.since_launch
GROUP BY o.city ORDER BY margin_per_night_order_inr;
