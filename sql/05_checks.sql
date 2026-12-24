-- STEP 1D: checks. Every "bad" count must be 0 or build.py stops with an error.
CREATE OR REPLACE TABLE checks AS
SELECT * FROM (VALUES
 ('Rows lost or gained while standardising',
   abs((SELECT count(*) FROM raw_orders) - (SELECT count(*) FROM orders_standard))),
 ('City spelling we do not recognise',
   (SELECT count(*) FROM orders_standard WHERE city IS NULL)),
 ('Order city differs from its store city',
   (SELECT count(*) FROM orders_standard o JOIN stores s USING (store_id) WHERE o.city <> s.city)),
 ('Z timestamp and legacy_pos disagree about being UTC',
   (SELECT count(*) FROM raw_orders WHERE (created_at LIKE '%Z') <> (source_system = 'legacy_pos'))),
 ('Duplicate copies that disagree on any value after fixing city and time',
   (SELECT count(*) FROM (
      SELECT order_id FROM (SELECT DISTINCT * EXCLUDE (source_system) FROM orders_standard)
      GROUP BY order_id HAVING count(*) > 1))),
 ('Refund with no delivered original order',
   (SELECT count(*) FROM refunds r LEFT JOIN orders_clean o USING (order_id) WHERE o.order_id IS NULL)),
 ('Order refunded for more than its GMV',
   (SELECT count(*) FROM orders_clean WHERE refund_amount > gmv)),
 ('Delivered order missing its delivery time',
   (SELECT count(*) FROM orders_clean WHERE delivered_minutes IS NULL)),
 ('Night order before launch',
   (SELECT count(*) FROM orders_clean WHERE is_night AND NOT since_launch)),
 ('Night order from a store not open at night',
   (SELECT count(*) FROM orders_clean o JOIN stores s USING (store_id) WHERE o.is_night AND NOT s.night_enabled)),
 ('Order from a customer with no experiment group',
   (SELECT count(*) FROM orders_clean WHERE experiment_group IS NULL)),
 ('Order outside the 16 weeks',
   (SELECT count(*) FROM orders_clean WHERE week_no NOT BETWEEN 1 AND 16)),
 ('Orders lost or gained when costs were joined',
   abs((SELECT count(*) FROM orders_clean) - (SELECT count(*) FROM order_margin))),
 ('Rupees of night store cost not passed on to any order',
   (SELECT CAST(round(abs((SELECT sum(store_cost) FROM store_nights) - (SELECT sum(store_cost) FROM order_margin))) AS BIGINT)))
) t(check_name, bad);
