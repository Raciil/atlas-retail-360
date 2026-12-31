-- CSV
CREATE OR REPLACE TABLE workspace.bronze_std.stores AS
SELECT *, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze_std/raw/stores__B0001_FULL.csv', format => 'csv', header => true, inferColumnTypes => false);

CREATE OR REPLACE TABLE workspace.bronze_std.calendar AS
SELECT *, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze_std/raw/calendar__B0001_FULL.csv', format => 'csv', header => true, inferColumnTypes => false);

CREATE OR REPLACE TABLE workspace.bronze_std.budgets AS
SELECT *, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze_std/raw/budgets__B0001_FULL.csv', format => 'csv', header => true, inferColumnTypes => false);

CREATE OR REPLACE TABLE workspace.bronze_std.crm_customers AS
SELECT *, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze_std/raw/crm_customers__B0001_FULL.csv', format => 'csv', header => true, inferColumnTypes => false);

CREATE OR REPLACE TABLE workspace.bronze_std.fx_rates AS
SELECT *, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze_std/raw/fx_rates__B0001_FULL.csv', format => 'csv', header => true, inferColumnTypes => false);

CREATE OR REPLACE TABLE workspace.bronze_std.opening_stock AS
SELECT *, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze_std/raw/opening_stock__B0001_FULL.csv', format => 'csv', header => true, inferColumnTypes => false);

CREATE OR REPLACE TABLE workspace.bronze_std.order_lines AS
SELECT *, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze_std/raw/order_lines__B0001_FULL.csv', format => 'csv', header => true, inferColumnTypes => false);

CREATE OR REPLACE TABLE workspace.bronze_std.stock_movements AS
SELECT *, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze_std/raw/stock_movements__B0001_FULL.csv', format => 'csv', header => true, inferColumnTypes => false);

-- JSONL
CREATE OR REPLACE TABLE workspace.bronze_std.orders AS
SELECT *, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze_std/raw/orders__B0001_FULL.jsonl', format => 'json', primitivesAsString => true);

CREATE OR REPLACE TABLE workspace.bronze_std.returns AS
SELECT *, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze_std/raw/returns__B0001_FULL.jsonl', format => 'json', primitivesAsString => true);

CREATE OR REPLACE TABLE workspace.bronze_std.customer_segment_events AS
SELECT *, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze_std/raw/customer_segment_events__B0001_FULL.jsonl', format => 'json', primitivesAsString => true);

CREATE OR REPLACE TABLE workspace.bronze_std.campaign_spend AS
SELECT *, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze_std/raw/campaign_spend__B0001_FULL.jsonl', format => 'json', primitivesAsString => true);

-- Parquet
CREATE OR REPLACE TABLE workspace.bronze_std.product_versions AS
SELECT *, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze_std/raw/product_versions__B0001_FULL.parquet', format => 'parquet');

CREATE OR REPLACE TABLE workspace.bronze_std.stock_counts AS
SELECT *, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze_std/raw/stock_counts__B0001_FULL.parquet', format => 'parquet');