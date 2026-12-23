-- STEP 1A: load the CSVs exactly as they are.
-- Every orders column is loaded as TEXT so nothing is silently "fixed" on the
-- way in. (Auto-detection could convert the 'Z' timestamps and hide the UTC issue.)

CREATE OR REPLACE TABLE raw_orders AS
SELECT * FROM read_csv('data/raw/orders.csv', header = true, all_varchar = true);

CREATE OR REPLACE TABLE customers AS
SELECT * FROM read_csv('data/raw/customers.csv', header = true);

CREATE OR REPLACE TABLE stores AS
SELECT * FROM read_csv('data/raw/stores.csv', header = true);

CREATE OR REPLACE TABLE riders AS
SELECT * FROM read_csv('data/raw/riders.csv', header = true);

CREATE OR REPLACE TABLE experiment AS
SELECT * FROM read_csv('data/raw/experiment_assignment.csv', header = true);
