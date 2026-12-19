-- =====================================================================
-- Atlas Retail 360 - Bronze MICRO (T01 a T16)
-- A lancer dans le SQL Editor de Databricks (Run all).
--
-- ATTENTION : la premiere commande de chaque table est un
-- CREATE OR REPLACE : lancer tout le fichier RECONSTRUIT Bronze
-- depuis zero (aucun doublon). Ne lancer qu'UNE fois par reconstruction.
-- Prerequis : les dossiers T01..T16 sont deja uploades dans
-- /Volumes/workspace/bronze/raw/
-- =====================================================================


-- ---------- T01 : remise globale ----------

CREATE OR REPLACE TABLE workspace.bronze.orders AS
SELECT *, 'T01' AS case_id, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze/raw/T01/orders__B0001_FULL.jsonl',
                format => 'json', primitivesAsString => true);

CREATE OR REPLACE TABLE workspace.bronze.order_lines AS
SELECT *, 'T01' AS case_id, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze/raw/T01/order_lines__B0001_FULL.csv',
                format => 'csv', header => true, inferColumnTypes => false);

CREATE OR REPLACE TABLE workspace.bronze.product_versions AS
SELECT *, 'T01' AS case_id, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze/raw/T01/product_versions__B0001_FULL.parquet',
                format => 'parquet');


-- ---------- T02 : retour restocke ----------

INSERT INTO workspace.bronze.orders BY NAME
SELECT *, 'T02' AS case_id, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze/raw/T02/orders__B0001_FULL.jsonl',
                format => 'json', primitivesAsString => true);

INSERT INTO workspace.bronze.order_lines BY NAME
SELECT *, 'T02' AS case_id, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze/raw/T02/order_lines__B0001_FULL.csv',
                format => 'csv', header => true, inferColumnTypes => false);

INSERT INTO workspace.bronze.product_versions BY NAME
SELECT *, 'T02' AS case_id, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze/raw/T02/product_versions__B0001_FULL.parquet',
                format => 'parquet');

CREATE OR REPLACE TABLE workspace.bronze.returns AS
SELECT *, 'T02' AS case_id, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze/raw/T02/returns__B0001_FULL.jsonl',
                format => 'json', primitivesAsString => true);


-- ---------- T03 : retour perdu ----------

INSERT INTO workspace.bronze.orders BY NAME
SELECT *, 'T03' AS case_id, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze/raw/T03/orders__B0001_FULL.jsonl',
                format => 'json', primitivesAsString => true);

INSERT INTO workspace.bronze.order_lines BY NAME
SELECT *, 'T03' AS case_id, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze/raw/T03/order_lines__B0001_FULL.csv',
                format => 'csv', header => true, inferColumnTypes => false);

INSERT INTO workspace.bronze.product_versions BY NAME
SELECT *, 'T03' AS case_id, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze/raw/T03/product_versions__B0001_FULL.parquet',
                format => 'parquet');

INSERT INTO workspace.bronze.returns BY NAME
SELECT *, 'T03' AS case_id, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze/raw/T03/returns__B0001_FULL.jsonl',
                format => 'json', primitivesAsString => true);


-- ---------- T04 : conversion CHF -> EUR ----------

INSERT INTO workspace.bronze.orders BY NAME
SELECT *, 'T04' AS case_id, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze/raw/T04/orders__B0001_FULL.jsonl',
                format => 'json', primitivesAsString => true);

INSERT INTO workspace.bronze.order_lines BY NAME
SELECT *, 'T04' AS case_id, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze/raw/T04/order_lines__B0001_FULL.csv',
                format => 'csv', header => true, inferColumnTypes => false);

INSERT INTO workspace.bronze.product_versions BY NAME
SELECT *, 'T04' AS case_id, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze/raw/T04/product_versions__B0001_FULL.parquet',
                format => 'parquet');

CREATE OR REPLACE TABLE workspace.bronze.fx_rates AS
SELECT *, 'T04' AS case_id, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze/raw/T04/fx_rates__B0001_FULL.csv',
                format => 'csv', header => true, inferColumnTypes => false);


-- ---------- T05 : stock ----------

CREATE OR REPLACE TABLE workspace.bronze.opening_stock AS
SELECT *, 'T05' AS case_id, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze/raw/T05/opening_stock__B0001_FULL.csv',
                format => 'csv', header => true, inferColumnTypes => false);

CREATE OR REPLACE TABLE workspace.bronze.stock_movements AS
SELECT *, 'T05' AS case_id, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze/raw/T05/stock_movements__B0001_FULL.csv',
                format => 'csv', header => true, inferColumnTypes => false);


-- ---------- T06 : annulation ----------

INSERT INTO workspace.bronze.orders BY NAME
SELECT *, 'T06' AS case_id, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze/raw/T06/orders__B0001_FULL.jsonl',
                format => 'json', primitivesAsString => true);

INSERT INTO workspace.bronze.order_lines BY NAME
SELECT *, 'T06' AS case_id, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze/raw/T06/order_lines__B0001_FULL.csv',
                format => 'csv', header => true, inferColumnTypes => false);

INSERT INTO workspace.bronze.product_versions BY NAME
SELECT *, 'T06' AS case_id, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze/raw/T06/product_versions__B0001_FULL.parquet',
                format => 'parquet');


-- ---------- T07 : CDC ----------

INSERT INTO workspace.bronze.orders BY NAME
SELECT *, 'T07' AS case_id, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze/raw/T07/orders__B0001_FULL.jsonl',
                format => 'json', primitivesAsString => true);

INSERT INTO workspace.bronze.order_lines BY NAME
SELECT *, 'T07' AS case_id, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze/raw/T07/order_lines__B0001_FULL.csv',
                format => 'csv', header => true, inferColumnTypes => false);

INSERT INTO workspace.bronze.product_versions BY NAME
SELECT *, 'T07' AS case_id, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze/raw/T07/product_versions__B0001_FULL.parquet',
                format => 'parquet');


-- ---------- T08 : budget ----------

INSERT INTO workspace.bronze.orders BY NAME
SELECT *, 'T08' AS case_id, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze/raw/T08/orders__B0001_FULL.jsonl',
                format => 'json', primitivesAsString => true);

INSERT INTO workspace.bronze.order_lines BY NAME
SELECT *, 'T08' AS case_id, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze/raw/T08/order_lines__B0001_FULL.csv',
                format => 'csv', header => true, inferColumnTypes => false);

INSERT INTO workspace.bronze.product_versions BY NAME
SELECT *, 'T08' AS case_id, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze/raw/T08/product_versions__B0001_FULL.parquet',
                format => 'parquet');

CREATE OR REPLACE TABLE workspace.bronze.budgets AS
SELECT *, 'T08' AS case_id, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze/raw/T08/budgets__B0001_FULL.csv',
                format => 'csv', header => true, inferColumnTypes => false);


-- ---------- T09 : validite du cout ----------

INSERT INTO workspace.bronze.orders BY NAME
SELECT *, 'T09' AS case_id, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze/raw/T09/orders__B0001_FULL.jsonl',
                format => 'json', primitivesAsString => true);

INSERT INTO workspace.bronze.order_lines BY NAME
SELECT *, 'T09' AS case_id, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze/raw/T09/order_lines__B0001_FULL.csv',
                format => 'csv', header => true, inferColumnTypes => false);

INSERT INTO workspace.bronze.product_versions BY NAME
SELECT *, 'T09' AS case_id, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze/raw/T09/product_versions__B0001_FULL.parquet',
                format => 'parquet');


-- ---------- T10 : taux hors delai ----------

INSERT INTO workspace.bronze.orders BY NAME
SELECT *, 'T10' AS case_id, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze/raw/T10/orders__B0001_FULL.jsonl',
                format => 'json', primitivesAsString => true);

INSERT INTO workspace.bronze.order_lines BY NAME
SELECT *, 'T10' AS case_id, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze/raw/T10/order_lines__B0001_FULL.csv',
                format => 'csv', header => true, inferColumnTypes => false);

INSERT INTO workspace.bronze.product_versions BY NAME
SELECT *, 'T10' AS case_id, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze/raw/T10/product_versions__B0001_FULL.parquet',
                format => 'parquet');

INSERT INTO workspace.bronze.fx_rates BY NAME
SELECT *, 'T10' AS case_id, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze/raw/T10/fx_rates__B0001_FULL.csv',
                format => 'csv', header => true, inferColumnTypes => false);


-- ---------- T11 : arrondi de la remise ----------

INSERT INTO workspace.bronze.orders BY NAME
SELECT *, 'T11' AS case_id, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze/raw/T11/orders__B0001_FULL.jsonl',
                format => 'json', primitivesAsString => true);

INSERT INTO workspace.bronze.order_lines BY NAME
SELECT *, 'T11' AS case_id, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze/raw/T11/order_lines__B0001_FULL.csv',
                format => 'csv', header => true, inferColumnTypes => false);

INSERT INTO workspace.bronze.product_versions BY NAME
SELECT *, 'T11' AS case_id, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze/raw/T11/product_versions__B0001_FULL.parquet',
                format => 'parquet');


-- ---------- T12 : segment client ----------

INSERT INTO workspace.bronze.orders BY NAME
SELECT *, 'T12' AS case_id, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze/raw/T12/orders__B0001_FULL.jsonl',
                format => 'json', primitivesAsString => true);

INSERT INTO workspace.bronze.order_lines BY NAME
SELECT *, 'T12' AS case_id, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze/raw/T12/order_lines__B0001_FULL.csv',
                format => 'csv', header => true, inferColumnTypes => false);

INSERT INTO workspace.bronze.product_versions BY NAME
SELECT *, 'T12' AS case_id, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze/raw/T12/product_versions__B0001_FULL.parquet',
                format => 'parquet');

CREATE OR REPLACE TABLE workspace.bronze.crm_customers AS
SELECT *, 'T12' AS case_id, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze/raw/T12/crm_customers__B0001_FULL.csv',
                format => 'csv', header => true, inferColumnTypes => false);

CREATE OR REPLACE TABLE workspace.bronze.customer_segment_events AS
SELECT *, 'T12' AS case_id, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze/raw/T12/customer_segment_events__B0001_FULL.jsonl',
                format => 'json', primitivesAsString => true);


-- ---------- T13 : commande partiellement facturee ----------

INSERT INTO workspace.bronze.orders BY NAME
SELECT *, 'T13' AS case_id, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze/raw/T13/orders__B0001_FULL.jsonl',
                format => 'json', primitivesAsString => true);

INSERT INTO workspace.bronze.order_lines BY NAME
SELECT *, 'T13' AS case_id, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze/raw/T13/order_lines__B0001_FULL.csv',
                format => 'csv', header => true, inferColumnTypes => false);

INSERT INTO workspace.bronze.product_versions BY NAME
SELECT *, 'T13' AS case_id, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze/raw/T13/product_versions__B0001_FULL.parquet',
                format => 'parquet');


-- ---------- T14 : chevauchement de versions ----------

INSERT INTO workspace.bronze.orders BY NAME
SELECT *, 'T14' AS case_id, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze/raw/T14/orders__B0001_FULL.jsonl',
                format => 'json', primitivesAsString => true);

INSERT INTO workspace.bronze.order_lines BY NAME
SELECT *, 'T14' AS case_id, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze/raw/T14/order_lines__B0001_FULL.csv',
                format => 'csv', header => true, inferColumnTypes => false);

INSERT INTO workspace.bronze.product_versions BY NAME
SELECT *, 'T14' AS case_id, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze/raw/T14/product_versions__B0001_FULL.parquet',
                format => 'parquet');


-- ---------- T15 : suppression / reactivation ----------

CREATE OR REPLACE TABLE workspace.bronze.t15_orders AS
SELECT *, 'T15' AS case_id, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze/raw/T15/orders__*.jsonl',
                format => 'json', primitivesAsString => true);

CREATE OR REPLACE TABLE workspace.bronze.t15_order_lines AS
SELECT *, 'T15' AS case_id, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze/raw/T15/order_lines__*.csv',
                format => 'csv', header => true, inferColumnTypes => false);

CREATE OR REPLACE TABLE workspace.bronze.t15_product_versions AS
SELECT *, 'T15' AS case_id, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze/raw/T15/product_versions__*.parquet',
                format => 'parquet');


-- ---------- T16 : cloture V1 / V2 ----------

CREATE OR REPLACE TABLE workspace.bronze.t16_orders AS
SELECT *, 'T16' AS case_id, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze/raw/T16/orders__*.jsonl',
                format => 'json', primitivesAsString => true);

CREATE OR REPLACE TABLE workspace.bronze.t16_order_lines AS
SELECT *, 'T16' AS case_id, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze/raw/T16/order_lines__*.csv',
                format => 'csv', header => true, inferColumnTypes => false);

CREATE OR REPLACE TABLE workspace.bronze.t16_product_versions AS
SELECT *, 'T16' AS case_id, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze/raw/T16/product_versions__*.parquet',
                format => 'parquet');


-- ---------- Controle final : nombre de lignes par cas ----------
SELECT case_id, COUNT(*) AS n_orders FROM workspace.bronze.orders GROUP BY case_id ORDER BY case_id;
SELECT case_id, COUNT(*) AS n_order_lines FROM workspace.bronze.order_lines GROUP BY case_id ORDER BY case_id;
