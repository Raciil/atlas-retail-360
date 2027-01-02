# Registre des changements

Ce registre reprend l'historique Git. Chaque ligne se vérifie avec `git show <commit>`.

## Versions

| Date | Changement | Commits | Effet |
|---|---|---|---|
| 24/11/2026 | Générateur, contrats de sources, cas T01 à T10, oracle indépendant | `34ef7bb` à `b42ca4b` | Données reproductibles avec la seed 42 |
| 25/11/2026 | Cas T11 à T16, 15 types d'anomalies | `5fc8ca7`, `4a19ec7` | Jeu perturbé et attendus calculés à part |
| 02/12/2026 | Enveloppe CDC et incidents I01 à I12 | `2031004`, `6f57e0e` | Un lot séparé par incident |
| 19 et 20/12/2026 | Bronze MICRO, Silver, snapshot CRM, trois modèles incrémentaux | `261dbcd` à `2a2d935` | La version source la plus haute gagne |
| 26/12/2026 | Faits, dimensions et marts STANDARD | `9b777f4` à `b53520b` | Première version des KPI |
| 01/01/2027 | Schémas MICRO et STANDARD séparés, rejets, publication certifiée, incidents | `7b2ca67` à `b04b486` | Lecture par vues certifiées |
| 01/01/2027 | Dimensions certifiées, conservation calculée sur les données, rupture limitée aux magasins ouverts | `5454f57` | Le taux de rupture baisse, les jours fermés ne comptent plus |
| 01/01/2027 | Orchestration, contrôle local et distant, clôture V1 et V2 | `aecd2b7`, `4d9e13f`, `bfd9bd0` | Installation et clôture par script |
| 02/01/2027 | ROAS limité aux mois et pays avec dépense | `567a761` | 0,57 au lieu de 10,0 |
| 02/01/2027 | Calendrier en seed, sélecteurs, preuves de convergence | `279005f` à `0d86201` | Trois exécutions identiques |
| 02/01/2027 | Fusion des travaux de l'équipe, livrables de référence | `013aff0`, `00ebffb` | Une seule version à évaluer |

## Changements de contrat

| Incident | Changement | Décision |
|---|---|---|
| I07 | Le schéma d'une source change | Chargement bloqué, puis migration explicite. Preuves : `proofs/I07.txt`, `proofs/I07_migrated.txt` |
| I11 | Deux clients fusionnent | Colonne `canonical_customer_id` ajoutée, identifiant d'origine conservé |
| I12 | Une colonne de mesure est renommée | Publication bloquée, l'ancienne version reste lue. Preuve : `proofs/I12.txt` |

## Changements de chiffres déjà publiés

| Période | V1 | V2 | Écart | Cause |
|---|---|---|---|---|
| Janvier 2026, CA net | 481 820,88 EUR | 481 824,13 EUR | +3,25 EUR | Correction de prix I03 |
| Janvier 2026, marge | 123 339,14 EUR | 123 342,39 EUR | +3,25 EUR | Correction de prix I03 |

V1 reste consultable dans `workspace.certified.v_cloture`.

## Journal des risques

| Risque | Effet | Réponse | État |
|---|---|---|---|
| Trois ventes sans taux de change | CA de septembre 2026 incomplet | Statut `CERTIFIED_PARTIAL`, affiché dans les tableaux de bord | Ouvert : taux à obtenir |
| Quota ou arrêt de Databricks Free Edition | Démonstration impossible | PDF des tableaux de bord et preuves dans Git | Suivi |
| Historique Delta limité dans le temps | Lecture d'un ancien état impossible | Résultats enregistrés dans `proofs/` | Traité |
| Incrémental plus lent qu'une reconstruction à ce volume | Pas de gain de temps | Mesuré dans `proofs/performance.csv`, choix expliqué dans `ARCHITECTURE.md` | Accepté |
