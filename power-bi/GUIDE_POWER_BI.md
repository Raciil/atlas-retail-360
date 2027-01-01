# Power BI : construire le rapport

Il faut Power BI Desktop (Windows) et une publication certifiée (`python tools/run_pipeline.py --partial`).

## 1. Se connecter

1. **Accueil > Obtenir les données > Azure Databricks** (ou **Databricks**, selon votre version).
2. Nom du serveur : le `host` de `profiles.yml`. Chemin HTTP : le `http_path`.
3. Mode : **Importer**. Authentification : **jeton d'accès personnel**.
4. Dans `workspace > certified`, cochez seulement des vues qui commencent par `v_`.

Ne vous connectez jamais à `gold_std` : ces tables ne sont pas certifiées.

| Vue | Nom dans Power BI |
|---|---|
| `v_fct_std_ventes_retours` | `fct_ventes` |
| `v_fct_std_stock_journalier` | `fct_stock` |
| `v_fct_std_budget_vs_reel` | `fct_budget` |
| `v_fct_std_marketing` | `fct_marketing` |
| `v_mart_croissance` | `mart_croissance` |
| `v_mart_taux_retour` | `mart_retour` |
| `v_mart_qualite` | `mart_qualite` |
| `v_dim_date`, `v_dim_magasin`, `v_dim_produit`, `v_dim_client`, `v_dim_canal`, `v_dim_campagne` | le même nom sans `v_` |

## 2. Préparer dans Power Query (Transformer les données)

1. Supprimez la colonne `publication_id` partout.
2. `dim_produit` : **filtrez `is_current` = Vrai**. Sans ce filtre, un produit a plusieurs lignes et la relation est refusée.
3. `fct_budget` : ajoutez la colonne personnalisée `date_mois` = `Date.FromText([budget_month] & "-01")`, type Date.
4. `fct_marketing` : même colonne avec `[mois]`.
5. Fermez et appliquez.

## 3. Créer les deux tables calculées

Créez `dim_pays` et `dim_famille` (début de `mesures.dax`). Marquez `dim_date` comme **table de dates** (colonne `calendar_date`).

## 4. Créer les relations

Toutes sont de type **un à plusieurs**, filtre dans **un seul sens** (dimension vers faits).

| Dimension | Colonne | Table | Colonne |
|---|---|---|---|
| dim_date | calendar_date | fct_ventes | event_date |
| dim_date | calendar_date | fct_stock | stock_date |
| dim_date | calendar_date | fct_budget | date_mois |
| dim_date | calendar_date | fct_marketing | date_mois |
| dim_date | calendar_date | mart_croissance | mois |
| dim_date | calendar_date | mart_retour | mois_vente |
| dim_date | calendar_date | mart_qualite | mois |
| dim_magasin | store_id | fct_ventes | store_id |
| dim_magasin | store_id | fct_stock | store_id |
| dim_produit | product_id | fct_ventes | product_id |
| dim_produit | product_id | fct_stock | product_id |
| dim_client | customer_id | fct_ventes | customer_id |
| dim_canal | channel | fct_ventes | channel |
| dim_canal | channel | fct_budget | channel |
| dim_campagne | campaign_id | fct_ventes | campaign_id |
| dim_campagne | campaign_id | fct_marketing | campaign_id |
| dim_pays | country | dim_magasin | country |
| dim_pays | country | fct_budget | country |
| dim_pays | country | fct_marketing | country |
| dim_pays | country | mart_croissance | country |
| dim_famille | family_id | fct_ventes | family_id |
| dim_famille | family_id | fct_budget | family_id |
| dim_famille | family_id | mart_retour | family_id |

Ne reliez **pas** `dim_famille` à `dim_produit` : un produit peut changer de famille, et les ventes gardent leur famille d'origine.
Si Power BI a créé d'autres relations tout seul, supprimez-les.

## 5. Coller les mesures, puis construire 4 pages

Filtre sur toutes les pages : `calendar_date` du 01/09/2024 au 31/08/2026.
Segments à répéter : `year_month`, `dim_pays[country]`.

| Page | Cartes | Graphiques |
|---|---|---|
| **1. Direction** | CA net, Marge, Taux de marge, Croissance comparable, Atteinte du budget, Statut de la publication | Courbes CA net et Budget par mois ; barres Croissance par pays |
| **2. Ventes et marge** | Ventes avant retours, Montant des retours, Panier moyen, Clients acheteurs | Barres Taux de marge par famille ; matrice magasin x canal (CA net, Marge, Taux) ; courbe Taux de marge |
| **3. Stock et retours** | Taux de rupture, Stock fin de période, Taux de retour | Courbe Taux de rupture par mois ; barres par magasin ; Taux de retour par famille |
| **4. Marketing et qualité** | Dépense marketing, ROAS, Ventes non valorisées, Retours rejetés | Barres ROAS par campagne ; tableau `mart_qualite` (mois, statut, motif, devise, lignes) |

Les ventes non valorisées datent de **septembre 2026**. Sur la page 4, et pour la carte « Statut de la publication »,
désactivez donc le filtre de dates : sinon elles disparaissent et la publication paraît complète.

Certaines mesures ne réagissent pas à tous les filtres, parce que leur table n'a pas le détail :
Croissance comparable (pays seulement), Taux de retour (famille seulement).
N'affichez pas ces mesures par magasin.

## 6. Vérifier la concordance des 5 KPI

1. `python tools/concordance_kpi.py` écrit `proofs/concordance_kpi.csv`.
2. Recopiez les valeurs lues dans Power BI et dbt Charts, avec toutes leurs décimales.
3. Un écart supérieur à 0,01 EUR ou 0,0001 est à expliquer.

Valeurs obtenues hors Databricks sur les mêmes données (seed 42, incidents I01 à I09 et I11 chargés) :

| KPI | Valeur de référence |
|---|---|
| CA net | 10 493 656,23 EUR |
| Marge | 2 800 043,80 EUR |
| Taux de marge | 26,68 % |
| Croissance comparable | -5,14 % |
| Atteinte du budget | 159,19 % |

## 7. Enregistrer

Enregistrez `power-bi/atlas_retail.pbix`. Mettez des captures des 4 pages dans `proofs/power-bi/`.
Un `.pbix` en mode Importer contient les données : ici elles sont synthétiques, donc on peut le versionner
s'il pèse moins de 100 Mo (limite GitHub). Le jeton n'est pas enregistré dans le fichier.
