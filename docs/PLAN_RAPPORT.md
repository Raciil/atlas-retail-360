# Plan du rapport (20 à 30 pages)

Ce plan indique où trouver la matière. Le texte doit être écrit par l'équipe : chacun sera interrogé dessus.

| Partie | Pages | Matière |
|---|---|---|
| 1. Contexte et question | 2 | `PROJECT_GUIDE.md` section 1 |
| 2. Architecture et décisions | 3 | `ARCHITECTURE.md` |
| 3. Générateur, anomalies, oracles | 3 | `generator/`, `oracles/`, 140 tests pytest |
| 4. Silver et règles CDC | 3 | `silver_std_order_lines.sql`, T07, T15, I01, I02 |
| 5. Règles de vente, retour, coût | 3 | `int_std_sales_lines.sql`, `int_std_returns.sql`, T01 à T04 |
| 6. Gold et KPI | 3 | `CATALOGUE_KPI.md`, `DICTIONNAIRE.md` |
| 7. Qualité et recette | 3 | 44 tests dbt, `std_rejets`, T01 à T16 |
| 8. Incidents | 3 | `FICHES_INCIDENTS.md` : 3 en détail, 9 en tableau |
| 9. Publication et exploitation | 2 | `publish.py`, `RUNBOOK.md` |
| 10. Tableaux de bord et analyse | 3 | `charts/`, Power BI, `NOTE_DIRECTION.md` |
| 11. Limites et suite | 1 | fin de `ARCHITECTURE.md` |

## Questions probables à la soutenance

- Pourquoi garder les montants en texte dans Bronze ?
- Que se passe-t-il si la version 3 arrive après la version 4 ?
- Où va le centime qui reste quand on répartit une remise ?
- Pourquoi ne pas joindre le budget aux ventes ?
- Comment prouver que l'incrémental donne le même résultat qu'une reconstruction ?
- Que voit le lecteur si la publication s'arrête au milieu ?

## Journal de contribution (à remplir par chacun)

| Membre | Partie | Commits | Ce que je sais expliquer |
|---|---|---|---|
| | | | |
