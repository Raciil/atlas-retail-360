# Usage de l'assistant IA

Le sujet autorise l'IA à condition de citer les usages, de vérifier les résultats et de savoir défendre chaque choix.

| Partie | Apport de Claude | Vérification par l'équipe |
|---|---|---|
| Générateur, oracles, tests | Code proposé fichier par fichier | pytest ; cas T01 à T16 calculés à la main |
| Corrections dbt, rejets, tests | Code proposé | `dbt test` sur Databricks |
| Outils : publication, clôture, incidents, preuves | Code proposé | Exécution sur Databricks, `proofs/` |
| Power BI | Relations, mesures DAX, guide | Pages construites à la main ; 5 KPI comparés au SQL |
| dbt Charts | Fichiers YAML | Rendu et concordance |
| Documents | Premières versions | **À relire et à corriger par l'équipe** |

Erreurs de l'IA trouvées en vérifiant : premier ROAS trompeur (10,0 au lieu de 0,57) ; deux KPI de concordance différents de ceux du sujet.

**À compléter par chaque membre :** ce que j'ai écrit moi-même, ce que j'ai modifié, ce que je sais expliquer.
