-- STEP 1C: the M1 table. Each issue, rows affected, and the fix.
CREATE OR REPLACE TABLE dq_issues AS
SELECT * FROM (VALUES
 (1, 'City spelled a non-standard way',
   (SELECT count(*) FROM raw_orders WHERE city NOT IN ('Bengaluru','Mumbai','Gurugram','Hyderabad')),
   'Trim, lowercase, map 13 raw spellings to 4 cities'),
 (2, 'Timestamp in UTC, not IST',
   (SELECT count(*) FROM raw_orders WHERE created_at LIKE '%Z'),
   'Add 5h30m'),
 (3, 'Duplicate order rows',
   (SELECT count(*) - count(DISTINCT order_id) FROM raw_orders),
   'Keep one row per order_id'),
 (4, 'of which byte-for-byte copies',
   (SELECT count(*) FROM raw_orders) - (SELECT count(*) FROM (SELECT DISTINCT * FROM raw_orders)),
   'Same fix: a plain DISTINCT finds only these'),
 (5, 'Refund rows with negative GMV',
   (SELECT count(*) FROM raw_orders WHERE status = 'REFUNDED'),
   'Move to refunds table, link to original order'),
 (6, 'Test orders',
   (SELECT count(*) FROM raw_orders WHERE is_test = 'True'),
   'Remove'),
 (7, 'Cancelled orders',
   (SELECT count(*) FROM raw_orders WHERE status = 'CANCELLED'),
   'Exclude: questions ask for delivered orders')
) t(id, issue, raw_rows_affected, fix);

-- Before -> after. Each row starts where the previous one ended.
CREATE OR REPLACE TABLE dq_waterfall AS
WITH s AS (
  SELECT (SELECT count(*) FROM raw_orders)                                      AS raw,
         (SELECT count(*) FROM orders_deduped)                                  AS dedup,
         (SELECT count(*) FROM orders_deduped WHERE NOT is_test)                AS no_test,
         (SELECT count(*) FROM orders_deduped WHERE NOT is_test AND status <> 'REFUNDED') AS no_refund,
         (SELECT count(*) FROM orders_clean)                                    AS final)
SELECT 1 AS step, 'Raw rows' AS stage, 0 AS removed, raw AS rows_left FROM s
UNION ALL SELECT 2, 'Remove duplicates',            raw - dedup,         dedup     FROM s
UNION ALL SELECT 3, 'Remove test orders',           dedup - no_test,     no_test   FROM s
UNION ALL SELECT 4, 'Move refunds to own table',    no_test - no_refund, no_refund FROM s
UNION ALL SELECT 5, 'Exclude cancelled (delivered orders left)', no_refund - final, final FROM s
ORDER BY step;
