# Architecture et décisions

```mermaid
flowchart LR
  G[Générateur Python<br>14 sources, 15 anomalies, 12 incidents] --> B[Bronze<br>texte brut, file_name]
  B --> S[Silver<br>types, versions, rejets]
  S --> I[Intermediate<br>remise, devise, coût]
  I --> O[Gold<br>faits, dimensions, marts]
  O --> T{Tests dbt et contrôles}
  T -- échec --> X[BLOCKED<br>ancienne publication conservée]
  T -- succès --> C[certified.v_*]
  C --> P[Power BI]
  C --> D[dbt Charts]
  O --> L[closure<br>V1, V2]
```

## Modèle en étoile

```mermaid
erDiagram
  dim_date ||--o{ fct_ventes_retours : event_date
  dim_magasin ||--o{ fct_ventes_retours : store_id
  dim_produit ||--o{ fct_ventes_retours : product_id
  dim_client ||--o{ fct_ventes_retours : customer_id
  dim_canal ||--o{ fct_ventes_retours : channel
  dim_campagne ||--o{ fct_ventes_retours : campaign_id
  dim_date ||--o{ fct_stock_journalier : stock_date
  dim_magasin ||--o{ fct_stock_journalier : store_id
  dim_produit ||--o{ fct_stock_journalier : product_id
  dim_canal ||--o{ fct_budget_vs_reel : channel
  dim_campagne ||--o{ fct_marketing : campaign_id
```

## Grain des faits

| Fait | Une ligne représente | Clé | Date de référence | Additivité |
|---|---|---|---|---|
| `fct_std_ventes_retours` | une ligne facturée, ou un retour | `event_key` | facture ou retour, date locale | additif |
| `fct_std_stock_journalier` | un produit, un magasin, un jour | `product_id`, `store_id`, `stock_date` | fin de journée | **semi-additif** : jamais additionné dans le temps |
| `fct_std_budget_vs_reel` | un mois, un pays, un canal, une famille | ces 4 colonnes | mois | additif, à ce grain seulement |
| `fct_std_marketing` | un mois, une campagne, un pays | ces 3 colonnes | mois | additif ; le ROAS ne l'est pas |

## Décision 1 : séparer l'ingestion et dbt

- **Contexte :** les fichiers arrivent par lots, parfois cassés ou rejoués.
- **Choix :** Python et le SQL d'ingestion copient les fichiers dans Bronze, en texte, sans correction. dbt commence après.
- **Autre option :** typer et corriger au chargement. Plus court, mais la valeur d'origine, comme `12,5O`, serait perdue.
- **Conséquence :** toutes les règles sont dans dbt, donc visibles et testées. Il y a deux outils à lancer.
- **Vérification :** `python tools/preuves.py trace` (chaque ligne brute, avec numéro et empreinte) et `conservation` (un seul devenir par ligne).

## Décision 2 : historiser par validité métier, et garder un snapshot à part

- **Contexte :** les coûts et les segments changent, parfois avec effet rétroactif (I05).
- **Choix :** les dimensions historiques utilisent les dates métier des sources, en intervalles `[début, fin[`. Le snapshot du CRM garde seulement les états observés.
- **Autre option :** tout faire avec des snapshots. Un changement rétroactif serait daté du jour où on l'a vu, donc faux.
- **Conséquence :** une correction d'historique recalcule les ventes concernées. Deux lectures existent : segment de l'époque, segment actuel.
- **Vérification :** T09, T12, T14, `test_no_period_overlap`, `oracle_snapshot_crm`.

## Décision 3 : publier par registre et vues certifiées

- **Contexte :** une panne au milieu d'une copie mélangerait deux versions (I10).
- **Choix :** chaque publication est copiée avec son identifiant. Les vues `v_*` ne montrent que la dernière inscrite au registre, et l'inscription se fait en dernier. Une clôture n'est jamais modifiée : une correction crée V2.
- **Autre option :** remplacer les tables sur place. Moins de stockage, mais des états intermédiaires visibles.
- **Conséquence :** l'espace utilisé augmente à chaque publication. Il faudra purger les anciennes.
- **Vérification :** `proofs/I10.txt`, `proofs/I12.txt`, `proofs/I03.txt`.

## Pourquoi 66 modèles et non 30

Le sujet vise 18 à 30 modèles. Le projet en compte 66 :

- **35** forment la chaîne STANDARD, celle qui alimente les tableaux de bord ;
- **16** sont la recette T01 à T16, un par cas ;
- **15** sont la copie MICRO des mêmes règles, qui permet de tester la recette.

C'est notre principale dette technique : une règle modifiée doit l'être deux fois. La solution serait un seul jeu de modèles avec une variable pour choisir la source. Nous l'avons reportée, car elle oblige à revalider toute la chaîne.

Construction ciblée : `dbt run --selector recette`, `standard` ou `publication`.

## Matérialisations

| Type | Où | Pourquoi |
|---|---|---|
| Incrémental | lignes, retours, mouvements, rejets | volumes les plus élevés, arrivées par lots |
| Table | le reste de Silver, Gold | relue souvent par les tests et les tableaux de bord |
| Vue | recette T01 à T16 | quelques lignes, toujours à jour |

## Ce que dit la mesure de performance

Médiane de 3 exécutions sur STANDARD, 1 thread, warehouse démarré (`proofs/performance.csv`) :

| Modèle | Reconstruction | Incrémental |
|---|---|---|
| Lignes de commande (63 000 lignes) | 2,78 s | 3,76 s |
| Retours (4 300 lignes) | 2,43 s | 3,17 s |
| Mouvements de stock (65 000 lignes) | 2,74 s | 3,30 s |

À ce volume, l'incrémental est plus lent : comparer les versions et fusionner coûte plus que tout recalculer. Nous le gardons pour son comportement, qui refuse une version plus ancienne, et non pour sa vitesse. Un gain sur de plus gros volumes est probable, mais n'a pas été mesuré.

## Limites connues

- Les règles MICRO et STANDARD sont en double (voir ci-dessus).
- `raw_records` garde les lignes brutes, mais les tables Bronze d'origine n'ont pas ces colonnes.
- Le premier chargement de Bronze est hors de `run_pipeline.py` : il passe par `setup_databricks.py`.
- Un seul compte par membre : les rôles ne sont pas testés avec un second utilisateur.
