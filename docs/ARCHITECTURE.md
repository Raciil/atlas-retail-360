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

## Décision 1 : Bronze garde tout en texte

- **Contexte :** les sources contiennent des erreurs, comme le prix `12,5O`.
- **Choix :** aucune conversion dans Bronze. Silver convertit avec `try_cast` et explique chaque rejet.
- **Autre option :** typer au chargement. Plus simple, mais la valeur d'origine serait perdue.
- **Conséquence :** toute la conversion est dans dbt, donc visible et testée.

## Décision 2 : publier par registre et vues certifiées

- **Contexte :** une panne au milieu d'une copie mélangerait deux publications (I10).
- **Choix :** chaque publication est copiée avec son identifiant. Les vues `v_*` ne montrent que la dernière inscrite au registre, et l'inscription se fait en dernier.
- **Autre option :** remplacer les tables sur place. Moins de stockage, mais des états intermédiaires visibles.
- **Conséquence :** l'espace utilisé augmente à chaque publication. Il faudra purger les anciennes.

## Décision 3 : clôture figée, correction en V2

- **Contexte :** une facture de janvier est corrigée en septembre (I03).
- **Choix :** V1 n'est jamais modifiée. V2 est calculée à part et l'écart est expliqué.
- **Autre option :** recalculer janvier. Le chiffre annoncé à la direction changerait sans trace.
- **Conséquence :** deux chiffres existent pour un même mois. Il faut toujours citer la version.

## Limites connues

- MICRO et STANDARD utilisent deux copies des mêmes règles. Une règle modifiée doit l'être deux fois.
- Bronze n'a pas encore `row_number`, `record_hash` ni le contenu d'origine de la ligne.
- Le chargement de Bronze se fait dans le SQL Editor, hors de `run_pipeline.py`.
- Un seul compte par membre : les rôles de lecture ne sont pas testés avec un second utilisateur.
