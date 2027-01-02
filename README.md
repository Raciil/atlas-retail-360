# Atlas Retail 360

Plateforme décisionnelle pour le retail : une vision unifiée pour des décisions rentables.

## Contexte
12 magasins + e-commerce, 3 pays (FR, CH, TN), 1000 produits, 6 familles.
Problème : les ventes augmentent mais la marge baisse, les stocks sont incohérents,
et des campagnes semblent rentables alors que des commandes sont retournées.

## Technologies
Python, Databricks, Delta Lake, dbt, dbt Charts, Power BI

## Équipe
- Mouhamed Racil Tounsy
- Mouadh Sassi
- Nour Houda Jouini
- Nermine Jbeli

## Installation

```bash
git clone https://github.com/Raciil/atlas-retail-360.git
cd atlas-retail-360
python -m venv .venv
source .venv/bin/activate        # Windows PowerShell : .venv\Scripts\Activate.ps1
pip install -r requirements.txt
pytest -q
```

## Générer les données (données synthétiques uniquement)

| Commande | Résultat |
|---|---|
| `python -m generator.cli --profile STANDARD` | jeu propre : 14 sources dans `data/raw/standard/clean/` |
| `python -m generator.cli --profile STANDARD --scenario perturbed` | même jeu avec 15 anomalies injectées |
| `python -m generator.cli --profile STANDARD --scenario I03` | incident I03 (I01 à I12) : lots CDC séparés |
| `python -m generator.cli --profile MICRO` | cas de recette T01 à T16, un dossier par cas |
| `python -m generator.run_all` | tout ce qui précède, puis vérification de chaque manifest |

Options : `--seed` (défaut 42 : même seed, mêmes données), `--profile` (STANDARD ou SCALE),
`--output-dir` (défaut `data/raw`). Le dossier `data/` n'est pas versionné.

Contrôle indépendant d'un jeu écrit :

```bash
python -m oracles.invariants --dir data/raw/standard/clean
```

## Construire, tester et publier sur Databricks

Il faut un compte Databricks et Python 3.12. Copier `profiles.yml.example` en `profiles.yml` (jamais dans Git), y mettre `host`, `http_path` et `token`, puis :

```bash
dbt debug --project-dir atlas --profiles-dir .   # vérifier la connexion
python -m generator.run_all                      # générer MICRO, STANDARD et les incidents
python tools/setup_databricks.py                 # compte neuf : envoyer les fichiers, créer Bronze
python tools/run_pipeline.py --no-publish        # seed, modèles, snapshot, tests
python tools/preuves.py snapshot                 # états du CRM attendus par les tests
python tools/load_incident.py I01 I02            # incidents : ordre complet en tête du script
python tools/close_month.py 2026-01              # clôture V1
python tools/run_pipeline.py --partial           # publication certifiée
python tools/ci_local.py                         # contrôles avant chaque push, sans Databricks
```

Sur un compte neuf, le premier `run_pipeline.py` s'arrête sur `oracle_snapshot_crm` : la commande suivante crée les états attendus.

## Tableaux de bord

- **Power BI :** suivre `power-bi/GUIDE_POWER_BI.md`.
- **dbt Charts :** `DBT_PROFILES_DIR=. dct serve`, ou `dct render charts/direction.yml --format pdf -o proofs/direction.pdf`.

### Version à évaluer

| Livrable | Fichiers de référence |
|---|---|
| Rapport Power BI, quatre pages | `power-bi/atlas_retail.pbix` et `power-bi/atlas_retail.pdf` |
| Boards dbt Charts | `charts/direction.yml`, `charts/qualite.yml`, rendus dans `proofs/*.pdf` |
| Concordance des cinq KPI | `proofs/concordance_kpi.csv` |
| Documentation et lineage dbt, résultats, manifestes | `proofs/dbt/` et `proofs/manifests/`, créés par `python tools/dossier.py` |
| Installation et exploitation | ce README et `docs/` |

Les montants couvrent septembre 2024 à août 2026 : CA net de 10 493 656,23 EUR.
Septembre 2026, incomplet, ajoute 694,56 EUR de ventes et n'entre pas dans ces chiffres.

`powerbi/`, `renders/`, `SETUP.md` et `PROJECT_GUIDE.md` sont des travaux intermédiaires de l'équipe, conservés pour l'historique.
Leurs chiffres et leurs nombres de modèles ou de tests peuvent différer de la version finale.

## Organisation du dépôt

| Dossier | Rôle |
|---|---|
| `generator/` | fabrique les données, les 15 anomalies et les 12 incidents |
| `oracles/` | résultats de référence, indépendants du code de production |
| `tests/` | tests pytest |
| `ingestion/` | chargement de Bronze dans Databricks |
| `atlas/` | projet dbt : Silver, Gold, tests, snapshot |
| `tools/` | incidents, publication, orchestration, contrôles, performance |
| `charts/`, `power-bi/` | tableaux de bord |
| `docs/` | architecture, KPI, dictionnaire, runbook, fiches d'incidents, note à la direction |
| `proofs/` | preuves d'exécution |
| `data/` | sorties générées (ignoré par Git) |

## Principes
- Un manifest par génération : lots, fichiers, nombre de lignes, checksum.
- Les cas MICRO ont des réponses calculées à la main, indépendantes du code de production.
- La logique métier Silver et Gold est écrite en SQL dbt ; Python sert à générer, ingérer et contrôler.
