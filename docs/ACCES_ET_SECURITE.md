# Accès, sécurité et limites de l'environnement

| Produit | Édition et version | Authentification | Limite rencontrée | Repli |
|---|---|---|---|---|
| Databricks | Free Edition | Jeton personnel, durée limitée | Un compte par membre, quotas de calcul | Exports certifiés |
| dbt | Core 1.12.7, adaptateur 1.13.1 | `profiles.yml`, hors de Git | Installé et testé avec Python 3.12 | |
| Power BI | Desktop, Windows | Le même jeton | Pas de partage sans licence | Export PDF |
| dbt Charts | 1.0.0, local | `profiles.yml` | | Rendu PDF |
| GitHub | Codespace et Actions | Compte GitHub | | Clone local |

## Règles appliquées

- `profiles.yml`, `.env` et `data/` sont ignorés par Git. Seul `profiles.yml.example`, sans secret, est versionné.
- `tools/ci_local.py` cherche un jeton dans les fichiers suivis, avant chaque push et sur GitHub.
- Un jeton montré par erreur doit être supprimé et remplacé.
- Toutes les données sont synthétiques.

## Ce qui empêcherait un usage en production

- Pas de séparation réelle des droits (voir `QUALITE_ET_ROLES.md`).
- DEV et RECETTE sont des schémas d'un même espace, pas des environnements séparés.
- Aucun ordonnanceur : une personne lance le pipeline.
- Aucune garantie de service sur l'offre gratuite.
