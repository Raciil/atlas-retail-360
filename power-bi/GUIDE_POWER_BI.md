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
| `v_std_rejets` | `std_rejets` |
| `v_publication` | `publication` |
| `v_cloture` | `cloture` |
| `v_cloture_detail` | `cloture_detail` |
| `v_dim_date`, `v_dim_magasin`, `v_dim_produit`, `v_dim_client`, `v_dim_canal`, `v_dim_campagne` | le même nom sans `v_` |

## 2. Préparer dans Power Query (Transformer les données)

1. Supprimez la colonne `publication_id` partout, **sauf dans `publication`**. Dans `std_rejets`, supprimez aussi `payload`.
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
| dim_magasin | store_id | cloture_detail | store_id |
| dim_canal | channel | cloture_detail | channel |
| dim_famille | family_id | cloture_detail | family_id |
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

## 5. Coller les mesures, puis construire les 4 pages du sujet (section 15)

Filtre sur toutes les pages, sauf la page 4 : `calendar_date` du 01/09/2024 au 31/08/2026.
Segments à répéter sur les pages 1 à 3 : `year_month`, `dim_pays[country]`.

| Page | Cartes | Graphiques |
|---|---|---|
| **1. Pilotage direction** | CA net, Marge, Taux de marge, Croissance comparable, Atteinte du budget, Statut de la publication, Date de certification | Courbes CA net et Budget par mois ; barres Croissance comparable par pays |
| **2. Rentabilité commerciale** | Panier moyen, Clients acheteurs, ROAS, Dépense marketing | Barres Taux de marge par famille ; matrice magasin x canal (CA net, Marge, Taux) ; barres ROAS par campagne |
| **3. Stocks et retours** | Stock fin de période, Taux de rupture, Retours EUR, Taux de retour | Courbe Taux de rupture par mois ; barres Taux de rupture par magasin ; Taux de retour par famille |
| **4. Confiance et clôture** | Statut de la publication, Date de certification, Version publiée, Ventes non valorisées, Retours rejetés, Rejets ouverts | Segment `cloture_detail[version]` en **sélection unique** ; cartes CA clôture et Marge clôture ; table `cloture` (version, CA, marge, cause) ; carte Ecart V2 - V1 ; barres rejets par motif |

La page 4 répond à une demande précise du sujet : choisir entre « tel que clôturé » (V1) et « retraité » (V2),
sans jamais mélanger les deux. N'y mettez pas de filtre de dates : les ventes non valorisées datent de septembre 2026.

Sur la page 1, affichez toujours le statut. S'il vaut `CERTIFIED_PARTIAL`, ajoutez une zone de texte :
« Montants hors ventes sans taux de change ».

Croissance comparable se filtre par pays, et Taux de retour par famille. Ne les affichez pas par magasin.

## 6. Prouver la concordance des 5 KPI du sujet

1. `python tools/concordance_kpi.py` écrit `proofs/concordance_kpi.csv`.
2. Lisez les mêmes KPI dans Power BI et dans `charts/qualite.yml` (tableau de concordance), puis recopiez-les.
3. Tolérance : 0,01 EUR sur les montants, zéro sur les quantités.

Période : 01/09/2024 au 31/08/2026, tous pays. Pour le stock, filtrez le seul jour du 31/08/2026.

| KPI | Mesure Power BI | Sans incidents | Avec incidents |
|---|---|---|---|
| CA net | CA net | 10 493 639,05 EUR | 10 493 656,23 EUR |
| Marge | Marge | 2 800 264,91 EUR | 2 800 043,80 EUR |
| Budget de CA | Budget CA | 6 592 013,81 EUR | 6 592 013,81 EUR |
| Retours | Retours EUR | 601 078,98 EUR | 601 078,98 EUR |
| Stock au 31/08/2026 | Stock fin de période | 5 993 | 5 993 |

## 7. Enregistrer

Enregistrez `power-bi/atlas_retail.pbix`. Exportez aussi les 4 pages en PDF (**Fichier > Exporter > PDF**) : le sujet demande les deux.
Pour rafraîchir après une nouvelle publication : **Accueil > Actualiser**.
Un `.pbix` en mode Importer contient les données : ici elles sont synthétiques, donc on peut le versionner
s'il pèse moins de 100 Mo (limite GitHub). Le jeton n'est pas enregistré dans le fichier.
