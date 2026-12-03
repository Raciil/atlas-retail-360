# Atlas Retail 360

Plateforme décisionnelle pour le retail : une vision unifiée pour des décisions rentables.

## Contexte
12 magasins + e-commerce, 3 pays (FR, CH, TN), 1000 produits, 6 familles.
Problème : les ventes augmentent mais la marge baisse, les stocks sont incohérents,
et des campagnes semblent rentables alors que des commandes sont retournées.

## Technologies
Python, Databricks, Delta Lake, dbt, Power BI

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

## Organisation du dépôt

| Dossier | Rôle |
|---|---|
| `generator/` | fabrique les données : configuration, contrats, référentiels, ventes, stock, finance, anomalies, incidents, écriture des fichiers et manifest |
| `oracles/` | calculs de référence écrits à part, résultats attendus à la main, invariants indépendants |
| `tests/` | tests pytest du générateur et des oracles |
| `data/` | sorties générées (ignoré par Git) |

À venir : `ingestion/` (chargement Bronze sur Databricks) et `dbt_project/` (Silver, Gold, tests).

## Principes
- Un manifest par génération : lots, fichiers, nombre de lignes, checksum.
- Les cas MICRO ont des réponses calculées à la main, indépendantes du code de production.
- La logique métier Silver et Gold sera écrite en SQL dbt ; Python sert à générer, ingérer et contrôler.
