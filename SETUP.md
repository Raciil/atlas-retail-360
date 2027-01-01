# SETUP : reproduire le même travail sur ton compte

Suis les étapes **dans l'ordre**. Après chaque étape, compare avec le résultat attendu.
S'il est différent, **arrête-toi** et ne passe pas à la suite.

> Utilise **ton** compte Databricks et **ton** token. Ne partage jamais un token.

## 1. Récupérer le code

```powershell
git status
git switch feature/bronze-silver-gold
git pull
```
Si `git pull` refuse à cause de fichiers modifiés : `git stash`, puis `git pull`.

## 2. Préparer le PC (à la racine du projet)

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt dbt-core==1.12.7 dbt-databricks==1.13.1
python -m generator.run_all
python tools/flatten_standard.py
```
Copie `profiles.yml.example` en `profiles.yml` et mets ton `host`, `http_path` et `token`.

## 3. Repartir d'un Bronze STANDARD propre

**Attention :** cette étape **remplace** les tables `bronze_std`. On la fait **une seule fois, maintenant**.

1. Dans `workspace.bronze_std` → volume `raw`, vérifie que les 14 fichiers de `data\raw\standard_flat` sont là (sinon envoie-les, sans dossier).
2. Dans le SQL Editor, exécute tout `ingestion/bronze_standard.sql`.

`bronze_micro` : tu l'as déjà. Sinon, exécute `ingestion/bronze_micro.sql`.

## 4. Préparer les colonnes et la table de fusion (SQL Editor, une fois)

Obligatoire **avant** `dbt run`.

```sql
ALTER TABLE workspace.bronze_std.orders ADD COLUMNS
(source_system STRING, entity_key STRING, op STRING, event_ts STRING,
 ingested_at STRING, batch_id STRING, schema_version STRING);

ALTER TABLE workspace.bronze_std.order_lines ADD COLUMNS
(source_system STRING, entity_key STRING, op STRING, event_ts STRING,
 ingested_at STRING, batch_id STRING, schema_version STRING);

CREATE TABLE IF NOT EXISTS workspace.bronze_std.customer_merge_map
(source_customer_id STRING, canonical_customer_id STRING, valid_from STRING,
 map_version STRING, recorded_at STRING, file_name STRING);
```

## 5. Construire et vérifier

```powershell
cd atlas
dbt run --full-refresh --profiles-dir ..
dbt test --profiles-dir ..
cd ..
```
Attendu : `PASS=66` puis `PASS=38`.

Requête de **contrôle des totaux** (on la réutilise souvent) :
```sql
select event_type, status, count(*) as nb_rows,
       round(sum(ca_eur), 2) as sales, round(sum(cost_eur), 2) as cost
from workspace.gold_std.fct_std_ventes_retours
group by all order by 1, 2;
```
Attendu : `VENTE 54023`, ventes 11094718.03, coût 8039841.50 ; `RETOUR 3619`, -601078.98, -346467.37.

## 6. Envoyer les incidents

Dans `bronze_std/raw`, glisse les **dossiers** `I01` à `I12` de `data\raw\standard\`.
Envoyer ne change rien : on charge ensuite **un incident à la fois**.

## 7. I01 : rejeu

```sql
INSERT INTO workspace.bronze_std.orders BY NAME
SELECT *, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze_std/raw/I01/', format => 'json',
  primitivesAsString => true, recursiveFileLookup => true, pathGlobFilter => 'orders__*.jsonl');

INSERT INTO workspace.bronze_std.order_lines BY NAME
SELECT *, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze_std/raw/I01/', format => 'csv', header => true,
  inferColumnTypes => false, recursiveFileLookup => true, pathGlobFilter => 'order_lines__*.csv');
```
```powershell
cd atlas
dbt run --select source:bronze_std.orders+ source:bronze_std.order_lines+ --profiles-dir ..
```
Reste dans `atlas` jusqu'à la fin de I04.
Attendu (contrôle des totaux) : `VENTE 54026`, ventes 11095120.30, coût 8039948.93.

## 8. I02 : versions dans le désordre

Versions 2 et 4 d'abord :
```sql
INSERT INTO workspace.bronze_std.order_lines BY NAME
SELECT *, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze_std/raw/I02/', format => 'csv', header => true,
  inferColumnTypes => false, recursiveFileLookup => true, pathGlobFilter => '*B0002_CDC.csv');
```
```powershell
dbt run --select silver_std_order_lines+ --profiles-dir ..
```
Puis la version 3 en retard : même SQL avec `'*B0003_CDC.csv'`, puis même commande.
Vérification :
```sql
select source_version, unit_price_ht from workspace.silver_std.silver_std_order_lines
where order_id = 'O024193' and line_id = 'L2';
```
Attendu : version **4**, prix **389.82**.

## 9. I03 : correction ancienne et clôture

**D'abord V1** (avant de charger I03) :
```sql
CREATE SCHEMA IF NOT EXISTS workspace.closure;

CREATE TABLE IF NOT EXISTS workspace.closure.lines AS
SELECT 'V1' AS publication_id, * FROM workspace.gold_std.fct_std_ventes_retours
WHERE event_date BETWEEN '2026-01-01' AND '2026-01-31';

CREATE TABLE IF NOT EXISTS workspace.closure.register AS
SELECT '2026-01' AS period, publication_id, current_timestamp() AS certified_at,
       'B0001_FULL, I01, I02' AS batches, 'b04b486' AS git_commit, count(*) AS nb_rows,
       round(sum(ca_eur), 2) AS net_sales_eur, round(sum(cost_eur), 2) AS net_cost_eur,
       round(sum(ca_eur) - sum(cost_eur), 2) AS margin_eur
FROM workspace.closure.lines GROUP BY publication_id;
```
Charger la correction :
```sql
INSERT INTO workspace.bronze_std.order_lines BY NAME
SELECT *, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze_std/raw/I03/', format => 'csv', header => true,
  inferColumnTypes => false, recursiveFileLookup => true, pathGlobFilter => '*.csv');
```
```powershell
dbt run --select silver_std_order_lines+ --profiles-dir ..
```
Puis V2, **une seule fois** :
```sql
INSERT INTO workspace.closure.lines
SELECT 'V2', * FROM workspace.gold_std.fct_std_ventes_retours
WHERE event_date BETWEEN '2026-01-01' AND '2026-01-31';

INSERT INTO workspace.closure.register
SELECT '2026-01', 'V2', current_timestamp(), 'B0001_FULL, I01, I02, I03', 'b04b486', count(*),
       round(sum(ca_eur), 2), round(sum(cost_eur), 2), round(sum(ca_eur) - sum(cost_eur), 2)
FROM workspace.closure.lines WHERE publication_id = 'V2';

SELECT * FROM workspace.closure.register ORDER BY publication_id;
```
Attendu : V1 = 481820.88 (marge 123339.14), V2 = 481824.13 (marge 123342.39).

## 10. I04 : référentiel tardif

D'abord les ventes :
```sql
INSERT INTO workspace.bronze_std.orders BY NAME
SELECT *, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze_std/raw/I04/', format => 'json',
  primitivesAsString => true, recursiveFileLookup => true, pathGlobFilter => 'orders__*.jsonl');

INSERT INTO workspace.bronze_std.order_lines BY NAME
SELECT *, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze_std/raw/I04/', format => 'csv', header => true,
  inferColumnTypes => false, recursiveFileLookup => true, pathGlobFilter => 'order_lines__*.csv');
```
```powershell
dbt run --select source:bronze_std.orders+ source:bronze_std.order_lines+ --profiles-dir ..
```
```sql
select entity_key, reason, resolution_status from workspace.silver_std.std_rejets
where entity_key like 'O92%';
```
Attendu : 2 lignes `VERSION_PRODUIT_INVALIDE`, `OUVERT`.

Puis le produit et le client en retard :
```sql
ALTER TABLE workspace.bronze_std.product_versions ADD COLUMNS
(source_version INT, source_system STRING, entity_key STRING, op STRING,
 event_ts STRING, ingested_at STRING, batch_id STRING, schema_version STRING);

ALTER TABLE workspace.bronze_std.customer_segment_events ADD COLUMNS
(source_system STRING, entity_key STRING, op STRING, event_ts STRING,
 ingested_at STRING, batch_id STRING, schema_version STRING);

INSERT INTO workspace.bronze_std.product_versions BY NAME
SELECT *, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze_std/raw/I04/', format => 'parquet',
  recursiveFileLookup => true, pathGlobFilter => 'product_versions__*.parquet');

INSERT INTO workspace.bronze_std.customer_segment_events BY NAME
SELECT *, _metadata.file_name AS file_name
FROM read_files('/Volumes/workspace/bronze_std/raw/I04/', format => 'json',
  primitivesAsString => true, recursiveFileLookup => true,
  pathGlobFilter => 'customer_segment_events__*.jsonl');
```
```powershell
dbt run --select source:bronze_std.product_versions+ source:bronze_std.customer_segment_events+ --profiles-dir ..
cd ..
```
Relance la requête des rejets : les 2 lignes sont `RESOLU`.

## 11. I05, I06, I09, I08, I07 (à la racine, environnement activé)

```powershell
python tools\load_incident.py I05 I06 I09
python tools\load_incident.py I08
python tools\load_incident.py I07
python tools\load_incident.py I07 --migrate
```
Attendu :
- I05 : coût de P0635 de 3587.46 à 3851.10 ; I06 : un retour `REJETE` ; I09 : 3 ventes `TAUX_MANQUANT`.
- I08 : 54027 lignes après la suppression, 54028 après la réactivation.
- I07 : `B0002` chargé, `B0003` et `B0004` refusés ; avec `--migrate`, `B0003` est chargé.
- Totaux finaux : `VENTE 54028`, ventes 11095460.52, coût 8040292.57, plus 3 `NON_VALORISE` ; `RETOUR` 3620 acceptés et 1 rejeté.

## 12. Publication et I10

```powershell
python tools\publish.py
python tools\publish.py --partial
python tools\publish.py --partial --crash
```
Attendu : `BLOCKED 3 sales not valued`, puis `CERTIFIED_PARTIAL`, puis `Simulated crash`.
```sql
select distinct publication_id from workspace.certified.v_fct_std_ventes_retours;
```
Attendu : seulement la publication `CERTIFIED_PARTIAL` (pas celle interrompue).

## 13. I12 : colonne renommée

```powershell
$f = "atlas\models\gold\standard\mart_panier_moyen.sql"
(Get-Content $f) -replace 'as panier_moyen$', 'as panier_moyen_v2' | Set-Content $f
cd atlas
dbt run --select mart_panier_moyen --profiles-dir ..
cd ..
python tools\publish.py --partial
```
Attendu : `BLOCKED columns changed in mart_panier_moyen`. Puis **remettre la colonne** :
```powershell
git checkout -- atlas/models/gold/standard/mart_panier_moyen.sql
cd atlas
dbt run --select mart_panier_moyen --profiles-dir ..
cd ..
python tools\publish.py --partial
```

## 14. I11 : fusion client

Avant :
```sql
select count(distinct canonical_customer_id) as buyers, round(sum(ca_eur), 2) as sales
from workspace.gold_std.fct_std_ventes_retours
where event_type = 'VENTE' and status = 'VALORISE';
```
Attendu : 5176 acheteurs. Charger la correspondance :
```sql
INSERT INTO workspace.bronze_std.customer_merge_map
SELECT source_customer_id, canonical_customer_id, valid_from, map_version, recorded_at,
       'I11/' || _metadata.file_name
FROM read_files('/Volumes/workspace/bronze_std/raw/I11/customer_merge_map/',
  format => 'csv', header => true, inferColumnTypes => false);
```
```powershell
cd atlas
dbt run --select source:bronze_std.customer_merge_map+ --profiles-dir ..
cd ..
python tools\publish.py --partial
```
Relance la requête : **5175** acheteurs, CA identique (11095460.52).
Chez toi, la publication passe directement : la nouvelle colonne faisait déjà partie de ta première publication.

## 15. À la fin

- Les scripts réécrivent des fichiers dans `proofs/`. Pour ne pas écraser ceux du dépôt : `git checkout -- proofs`.
- **Ne relance plus** `bronze_standard.sql` : il effacerait les incidents chargés.
- `dbt test` va probablement échouer sur les tests à compteurs fixes (`std_conservation_*`) : c'est un point à corriger.
