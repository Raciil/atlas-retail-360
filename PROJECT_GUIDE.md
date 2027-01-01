# Atlas Retail 360 — Guide complet du projet

Ce document explique **tout le projet** : le contexte, les outils, ce qui a été fait,
pourquoi, et ce qui reste. Il est écrit pour qu'une personne qui n'a rien suivi puisse
tout comprendre, sans connaître les détails techniques à l'avance.

> Pour **reproduire** le projet sur son propre PC et son compte Databricks, voir `SETUP.md`.
> **Dernière mise à jour : 1er janvier 2027.**
> Ce guide-ci sert à **comprendre**.

---

## 1. Le projet en 30 secondes

**Atlas Retail** est une entreprise fictive : 12 magasins et un site web, en France, en Suisse
et en Tunisie. Les ventes sont en EUR, CHF et TND. La direction a un problème :

- le directeur commercial annonce **+18 % de croissance** ;
- le directeur financier constate une **baisse de marge** ;
- la logistique voit des **ruptures** alors que certains états affichent du stock ;
- les fichiers Excel donnent des **définitions différentes du chiffre d'affaires**.

**Notre mission (équipe Data) :** construire une plateforme qui produit des chiffres
**fiables** (CA, marge, retours, stock, budget), même quand :

- les sources se contredisent ;
- le passé change (une facture de janvier corrigée en septembre) ;
- les données contiennent des erreurs.

**Question centrale du projet :**
*comment fournir une vision fiable de la performance lorsque les systèmes sources se
contredisent et que le passé continue de changer ?*

Toutes les données sont **synthétiques** (inventées par notre générateur).

---

## 2. Vue d'ensemble : la chaîne de traitement

```
 Générateur Python         Databricks                 dbt                   Restitution
 ┌───────────────┐   ┌────────────────────┐   ┌──────────────────┐   ┌───────────────────┐
 │ fichiers CSV, │ → │ BRONZE : tables    │ → │ SILVER : nettoyé │ → │ Power BI          │
 │ JSONL, Parquet│   │ brutes, sans       │   │ GOLD : faits,    │   │ dbt Charts        │
 │ (+ erreurs)   │   │ correction         │   │ dimensions, KPI  │   │ (dashboard)       │
 └───────────────┘   └────────────────────┘   └──────────────────┘   └───────────────────┘
```

**Où en est-on ?** Bronze, Silver et Gold fonctionnent, les 12 incidents ont été exécutés et la
publication certifiée existe. La restitution (Power BI, dbt Charts) et le dossier final restent à faire
(voir section 12).

### Comment le projet fonctionne, du début à la fin

| Étape | Ce qui se passe | Où / commande |
|---|---|---|
| 1. Générer | Python crée les fichiers dans `data/raw/` et le manifeste | `python -m generator.run_all` |
| 2. Vérifier le générateur | pytest compare avec les attendus | `pytest` |
| 3. Envoyer (MICRO) | Les fichiers sont mis à plat puis envoyés dans le volume Databricks | `python tools/flatten_for_upload.py`, puis envoi manuel |
| 4. Bronze | Les fichiers deviennent des tables, sans correction | `ingestion/bronze_micro.sql` et `ingestion/bronze_standard.sql`, dans Databricks |
| 5. Silver | Typage et nettoyage | `atlas/models/silver/` |
| 6. Intermediate | Règles de vente et de retour (remise, devise, coût) | `atlas/models/intermediate/` |
| 7. Gold | Faits, dimensions et marts KPI | `atlas/models/gold/` |
| 8. Construire et tester | dbt exécute les modèles dans l'ordre des dépendances, puis les tests | dans `atlas/` : `dbt snapshot`, `dbt run`, `dbt test`, avec `--profiles-dir ..` |
| 9. Incidents | Chargement des lots I01 à I12 et reconstruction | `tools/load_incident.py` et SQL (voir `SETUP.md`) |
| 10. Publier | Contrôles, puis copie certifiée | `python tools/publish.py` |
| 11. Restituer | Power BI et dbt Charts lisent `workspace.certified.v_*` | pas encore fait |

---

## 3. Les outils et le rôle de chacun

| Outil | Rôle | Analogie |
|---|---|---|
| **Python** | Génère les données fictives, contrôles indépendants | L'usine qui fabrique les ingrédients |
| **Databricks (Free Edition)** | Stocke les données (tables Delta) et exécute les calculs | La cuisine et le garde-manger |
| **dbt Core + dbt-databricks** | Écrit les transformations en SQL, les organise et les teste | La recette |
| **SQL** | Langage des calculs | Les instructions de la recette |
| **Git / GitHub** | Historique du code, travail à plusieurs | Le cahier de recettes partagé |
| **pytest** | Teste le générateur et les oracles | Le contrôle qualité de l'usine |
| **Power BI + dbt Charts** | Affichent les résultats (à faire) | Le plat servi à la direction |

**Versions utilisées** (affichées par `dbt debug`) : dbt 1.12.7, adaptateur dbt-databricks 1.13.1,
Python 3.12.10, Windows 11.

**Règle d'or :** Databricks stocke les **données** ; Git stocke le **code**. Les données
et les secrets (token) ne vont **jamais** dans Git.

---

## 4. Structure du dépôt

```
atlas-retail-360/
├── generator/        Générateur de données (Python)
├── oracles/          Résultats corrects + calculatrice indépendante
├── tests/            pytest : générateur et oracles
├── ingestion/        bronze_micro.sql, bronze_standard.sql
├── tools/            flatten_for_upload.py
├── atlas/            Projet dbt
│   ├── macros/       normalize_text, test_no_period_overlap, to_eur
│   ├── snapshots/    snap_crm_customers.yml
│   ├── models/
│   │   ├── staging/        _sources.yml
│   │   ├── silver/         modèles silver_* (MICRO) et silver_std_* (STANDARD)
│   │   ├── intermediate/   int_sales_lines, int_returns, int_std_sales_lines, int_std_returns
│   │   ├── gold/           dim_*, fct_*, mart_*, schema.yml, _marts.yml
│   │   └── recette_micro/  t01_ca … t16_cloture
│   └── tests/        tests SQL (oracle_*, assert_*, std_*, grain)
├── profiles.yml.example, .env.example
├── pyproject.toml, requirements.txt, README.md, .gitignore
└── data/, profiles.yml   (PAS dans Git)
```

---

## 5. Le générateur de données (`generator/`)

**À quoi ça sert :** fabriquer des données réalistes, **reproductibles**, avec des erreurs
volontaires pour tester la robustesse.

- **14 sources** en 3 formats (JSONL, CSV, Parquet) : commandes, lignes de commande, retours,
  clients (CRM), événements de segment client, produits (avec versions de coût), magasins,
  stock d'ouverture, mouvements de stock, comptages, taux de change, budgets, dépenses
  marketing, calendrier.
- **Seed 42** : avec la même seed, on obtient exactement les mêmes données. C'est ce qui permet
  à chaque membre du groupe de générer les mêmes fichiers sur son PC.
- **3 profils** : MICRO (petits cas de test), STANDARD (environ 30 000 commandes), SCALE
  (jusqu'à 10×, optionnel).
- **15 anomalies volontaires** (A01 à A15), par exemple : doublon exact, doublon conflictuel,
  date impossible (30 février), montant mal formé (`12,5O`), produit inconnu, devise USD sans
  taux, taux CHF manquants, correction ancienne, version 3 reçue avant la version 2,
  suppression, réactivation, retour supérieur à la quantité vendue, stock négatif.
- **12 incidents** (I01 à I12) dans des lots séparés : rejeu, désordre, correction ancienne,
  référentiel tardif, historique rétroactif, retour excessif, rupture de schéma,
  suppression/réactivation, taux manquant, panne partielle, fusion client, mesure cassée.
- Un **manifeste** (`manifest.json`) liste les lots : fichiers, nombre de lignes, checksum.

Commande principale : `python -m generator.run_all`

---

## 6. Les oracles et les tests (`oracles/`, `tests/`)

**Idée clé :** pour savoir si nos chiffres sont justes, il faut une **référence indépendante**
du code de production. Copier la formule de production dans un test ne prouve rien.

- **Oracle** = le résultat correct, calculé **à la main** (par exemple T01 : CA = 207).
- `oracles/expected_micro.json` : résultats T01–T10 (issus du PDF).
- `oracles/expected_micro_extra.json` : résultats T11–T16 (nos cas).
- `oracles/reference_calc.py` : petite calculatrice Python indépendante.
- `tests/` : **131 tests pytest**, tous verts, qui vérifient le générateur et les oracles.

> pytest teste le **générateur** et les **oracles**. Il ne teste pas dbt.
> Les tests dbt sont dans `atlas/` : le dernier `dbt test` communiqué donne **PASS = 37/37** (le sujet exige 35 assertions).

---

## 7. L'architecture Bronze / Silver / Gold

| Couche | Contenu | Règle |
|---|---|---|
| **Bronze** | Fichiers copiés tels quels dans des tables | **Aucune correction**, même si la donnée est fausse. On garde aussi `file_name` et `case_id` |
| **Silver** | Typage (texte → nombres/dates), dédoublonnage, états CDC, historisation, rejets | Le nettoyage se fait **ici**, avec dbt |
| **Gold** | Faits (ventes, retours, stock, budgets), dimensions, indicateurs | Ce que le dashboard consomme |

**Pourquoi tout en texte dans Bronze ?** Si un prix arrive sous la forme `12,5O` (avec la lettre O),
Bronze doit le conserver tel quel. La conversion en nombre (et le rejet éventuel) se fait
dans dbt, pour pouvoir **expliquer** ce qui a été rejeté.

**État actuel :** les trois couches sont construites, pour MICRO et pour STANDARD.

---

## 8. Ce qui a été fait, étape par étape

### 8.1 Préparation de Databricks

1. Création du compte **Databricks Free Edition**.
2. Création d'un **schéma** `workspace.bronze` (le « rangement » des tables brutes).
3. Création d'un **volume** `workspace.bronze.raw` (le « casier » qui contient les fichiers).

### 8.2 Envoi des fichiers

Les fichiers de `data/raw/micro/clean/T01 … T16` ont été envoyés dans le volume, un dossier
par cas (`raw/T01`, `raw/T02`, …).

**Point important :** les fichiers doivent être **directement** dans `raw/T01`, sans
sous-dossier. Le générateur crée des sous-dossiers (`T01/orders/…`) ; le script
`tools/flatten_for_upload.py` les met à plat.

### 8.3 Création des tables Bronze

Chaque fichier devient une table avec `read_files(...)`. Deux colonnes sont ajoutées :
`case_id` (T01, T02…) et `file_name` (le fichier d'origine).

Tables Bronze communes (plusieurs cas, distingués par `case_id`) :
`orders`, `order_lines`, `product_versions`, `returns`, `fx_rates`, `opening_stock`,
`stock_movements`, `budgets`, `crm_customers`, `customer_segment_events`.

Tables séparées pour les cas CDC : `t15_orders`, `t15_order_lines`, `t15_product_versions`,
`t16_orders`, `t16_order_lines`, `t16_product_versions` (car ces cas ont des colonnes en plus,
comme `op` pour I/U/D).

**Deux types de commandes :**

- `CREATE OR REPLACE TABLE` : crée la table (et **efface** l'ancienne).
- `INSERT INTO` : **ajoute** des lignes à une table qui existe.

Le fichier `ingestion/bronze_micro.sql` contient toutes ces commandes dans le bon ordre.
Le lancer en entier reconstruit Bronze **depuis zéro**, sans doublons.

### 8.4 Connexion de dbt à Databricks

- `profiles.yml` contient `host`, `http_path`, `token` (le mot de passe). **Jamais dans Git.**
- `dbt debug` vérifie la connexion : résultat `All checks passed!`.
- `models/staging/_sources.yml` déclare à dbt les tables Bronze. C'est ce qui permet
  d'écrire `{{ source('bronze', 'orders') }}` dans un modèle.

### 8.5 Un modèle par cas de test

Chaque cas T01–T16 a un fichier SQL dans `atlas/models/recette_micro/`. `dbt run` l'exécute et crée une
**vue** dans `workspace.default`. On compare ensuite le résultat avec la réponse attendue.

### 8.6 Silver, intermediate et Gold (cas MICRO)

- **Silver :** `silver_order_lines`, `silver_orders`, `silver_product_versions` (chevauchement détecté sur T14 uniquement), `silver_returns`, `silver_fx_rates`, `silver_opening_stock`, `silver_stock_movements`, `silver_budgets`, puis clients et segments.
- **`int_sales_lines`** (remise au prorata, validité produit, taux à 7 jours) : validé sur T01–T04 et T07–T14.
- **`int_returns`** : validé sur T02 (CA −81, coût −60) et T03 (CA −81, coût 0).
- **Tests dbt automatiques** contre les oracles. Un échec a été provoqué volontairement (valeur modifiée) pour vérifier que le test détecte bien l'erreur.

### 8.7 Données STANDARD

- Tables Bronze STANDARD (`ingestion/bronze_standard.sql`), puis modèles `silver_std_*`.
- **3 modèles incrémentaux :** `silver_std_order_lines`, `silver_std_returns`, `silver_std_stock_movements`.
- **Stock journalier** (`fct_std_stock_journalier`) : 1 095 000 lignes, 1 500 couples produit × magasin, 132 266 jours de rupture. Conservation vérifiée (stock Gold = stock attendu = 5 993).
- **Faits :** ventes et retours, budget vs réel, marketing (ROAS).
- **Dimensions :** date, magasin, canal, campagne, produit, produit historique, client, client historique.
- **7 marts KPI :** clients récurrents, couverture de stock, croissance, panier moyen, qualité, rentabilité, taux de retour.
- **1 snapshot** du CRM.
- Total : **64 modèles** ; `dbt test` : **PASS = 37/37**.

---

## 9. Les règles métier essentielles (section 07 du sujet)

| Règle | Explication |
|---|---|
| **Date de vente** | Date **locale de facture** (fuseau du magasin) |
| **Ce qui compte comme vente** | Ligne **facturée**, **non annulée**, quantité facturée **> 0** |
| **Base d'une ligne** | `qty_invoiced × unit_price_ht − line_discount_ht` |
| **Remise de commande** | Répartie **au prorata** des bases positives. Les arrondis sont à 2 décimales ; le reliquat va à la ligne de plus grande base, puis au plus petit `line_id` (comparaison **texte**) |
| **Conversion en EUR** | Taux du jour de facture ; sinon le dernier taux **antérieur**, maximum **7 jours** ; sinon **quarantaine** (montant non valorisé) |
| **Coût** | `qty_invoiced ×` coût de la version produit valide à la date de facture, intervalle `[from, to[` |
| **Retour accepté** | Réduit le CA du montant `refund_ht` ; le coût n'est récupéré que si `restocked = true` |
| **CA net** | Ventes nettes − remboursements |
| **Marge** | CA net − coût net |
| **Budget** | Se compare **à son propre grain** (mois × pays × canal × famille). Interdit de joindre le budget à chaque vente puis de le sommer |
| **Stock fin de journée** | Ouverture + cumul des mouvements |

---

## 10. Les 16 cas de test (T01 à T16)

**Principe :** chaque cas est un **mini-scénario** dont on connaît la réponse exacte.
Si dbt retrouve la même réponse, la règle est correctement implémentée. T01–T10 viennent du
sujet. T11–T16 sont les 6 cas supplémentaires imposés au groupe.

Pour chaque cas : **situation → règle testée → résultat attendu → modèle dbt**.

### T01 — Remise globale (`t01_ca`)
Deux lignes : L1 = 2 × 100 avec remise ligne 20 (base 180), L2 = 1 × 50 (base 50).
Remise de commande : 23.
**Règle :** répartition au prorata : 23 × 180/230 = **18** et 23 × 50/230 = **5**.
**Résultat :** CA **207**, coût **140**, marge **67**.

### T02 — Retour remis en stock (`t02_retour`)
T01, puis retour accepté d'1 unité de L1, remboursement 81, `restocked = true`.
**Règle :** le CA baisse de 81 ; le coût (60) est récupéré car le produit retourne en stock.
**Résultat :** retour : CA −81, coût −60, marge −21. Cumul : CA **126**, coût **80**, marge **46**.

### T03 — Retour perdu (`t03_retour_perdu`)
Comme T02 mais `restocked = false`.
**Règle :** le CA baisse, le coût n'est **pas** récupéré.
**Résultat :** cumul : CA **126**, coût **140**, marge **−14**.

### T04 — Conversion de devise (`t04_ca`)
Vente de 100 CHF, coût 60 CHF, taux EUR/CHF du jour = 1,05.
**Règle :** vente et coût convertis avec le taux du jour de facture.
**Résultat :** CA **105 EUR**, coût **63**, marge **42**.

### T05 — Stock (`t05_stock`)
Ouverture 10, réception +5, vente −4, retour remis en stock +1.
**Règle :** stock = ouverture + mouvements ; un mouvement rejoué ne compte qu'une fois.
**Résultat :** stock final **12**.

### T06 — Ligne annulée (`t06_annulation`)
Ligne facturée (quantité 2, prix 100) mais `is_cancelled = true`.
**Règle :** une ligne annulée ne crée ni CA ni coût ; on signale l'incohérence.
**Résultat :** CA **0**, coût **0**, **1** anomalie « annulée mais facturée ».

### T07 — CDC, versions dans le désordre (`t07_cdc`)
Même ligne reçue en version 1 (prix 100), version 3 (prix 120), puis version 2 (prix 110, arrivée en dernier).
**Règle :** c'est le numéro `source_version` le plus élevé qui gagne, pas l'ordre d'arrivée.
**Résultat :** prix courant **120**, **une seule** ligne métier.

### T08 — Budget (`t08_budget`)
Deux ventes (60 et 40) sur le même mois / pays / canal / famille. Budget : 200.
**Règle :** on additionne d'abord les ventes au grain du budget, puis on joint le budget **une fois**.
**Résultat :** CA **100**, budget **200**, atteinte **50 %** (et non 25 %, erreur classique quand le budget est compté deux fois).

### T09 — Validité du coût (`t09_validite`)
Coût 40 avant le 15/01, 50 à partir du 15/01. Vente le 15/01 de 2 unités à 80.
**Règle :** intervalle `[from, to[` : le 15/01 appartient à la **nouvelle** version. Une seule version doit être jointe.
**Résultat :** CA **160**, coût **100**, marge **60**, 1 version jointe.

### T10 — Taux hors délai (`t10_taux_hors_delai`)
Facture en CHF le 10/01 ; le seul taux disponible date d'avant le 02/01 (plus de 7 jours).
**Règle :** pas de taux valable → pas de CA en EUR certifié.
**Résultat :** statut **NON_VALORISE**, CA EUR **null**, montant source **100 CHF** conservé.

### T11 — Arrondi de la remise (`t11_arrondi`)
Trois lignes de base 100, remise de commande 10.
**Règle :** 10/3 = 3,33 par ligne (total 9,99). Le reliquat de 0,01 va à la ligne de plus grande base ; en cas d'égalité, au plus petit `line_id` **en ordre texte** (`L10` < `L2` < `L9`).
**Résultat :** L10 = **3,34**, L2 = **3,33**, L9 = **3,33** (total 10).

### T12 — Segment client historique vs courant (`t12_segment`)
Le client C12 est STANDARD puis devient GOLD le 15/01. Commande du 10/01 (100) et du 20/01 (100).
**Règle :** deux lectures. *Historique* : segment valable au moment de la vente. *Courant* : segment d'aujourd'hui. Le total reste identique.
**Résultat :** historique **STANDARD 100 + GOLD 100** ; courant **GOLD 200**.

### T13 — Commande partiellement facturée (`t13_partiel`)
Quantité commandée supérieure à la quantité facturée.
**Règle :** seule la quantité **facturée** crée du CA.
**Résultat :** CA **94**, coût **60**, marge **34**.

### T14 — Versions de produit qui se chevauchent (`t14_chevauchement`)
Deux versions de coût valables en même temps pour le même produit.
**Règle :** on ne choisit pas au hasard ; la valorisation est **bloquée**.
**Résultat :** statut **BLOQUE**, CA certifié **null**.

### T15 — Suppression puis réactivation (`t15_suppression`)
Versions : v1 (insertion, 100), v5 (suppression), v4 (mise à jour, arrivée après v5), v6 (réactivation, 130).
**Règle :** la version la plus élevée gagne ; v4, arrivée en retard, est ignorée.
**Résultat :** après v5 : CA **0** ; état final (v6) : CA **130**.

### T16 — Clôture V1 / V2 (`t16_cloture`)
Janvier 2026 est clôturé avec un CA de 200. En septembre, le prix de la facture est corrigé (100 → 90, quantité 2).
**Règle :** une clôture publiée est **immuable**. La correction crée une nouvelle version **V2**, V1 reste consultable.
**Résultat :** V1 **200**, V2 **180**, écart **−20**.

### Tableau récapitulatif

| Cas | Thème | Résultat clé |
|---|---|---|
| T01 | Remise prorata | 207 / 140 / 67 |
| T02 | Retour restocké | cumul 126 / 80 / 46 |
| T03 | Retour perdu | cumul 126 / 140 / −14 |
| T04 | Devise | 105 / 63 / 42 |
| T05 | Stock | 12 |
| T06 | Annulation | 0, 1 anomalie |
| T07 | CDC | prix 120, 1 ligne |
| T08 | Budget | 50 % |
| T09 | Validité du coût | 160 / 100 / 60 |
| T10 | Taux hors délai | non valorisé |
| T11 | Arrondi | 3,34 / 3,33 / 3,33 |
| T12 | Segment | 100+100 vs 200 |
| T13 | Facturation partielle | 94 / 60 / 34 |
| T14 | Chevauchement | bloqué |
| T15 | Suppression/réactivation | 0 puis 130 |
| T16 | Clôture | 200 / 180 / −20 |

**État :** les 16 cas ont été exécutés dans dbt sur Databricks et donnent les résultats attendus.

---

## 11. Problèmes rencontrés et leçons

| Problème | Cause | Leçon |
|---|---|---|
| Résultat T09 doublé (320 au lieu de 160) | Le même lot a été chargé **deux fois** dans Bronze (`INSERT INTO` relancé) | Un rejeu ne doit pas changer les résultats. C'est exactement l'incident **I01** du sujet. Il faudra un dédoublonnage en Silver |
| `CF_PATH_DOES_NOT_EXIST_FOR_READ_FILES` | Chemins dans le SQL faux : les fichiers étaient à plat, pas dans des sous-dossiers | Vérifier la structure dans le volume avant d'écrire le SQL |
| `INVALID_USAGE_OF_STAR_OR_REGEX` sur T05 | Utilisation de `select *` dans une requête avec fonction de fenêtre | Lister les colonnes explicitement |
| `0E-8` affiché à la place de 0 | Affichage normal d'un décimal égal à zéro dans Databricks | Pas une erreur |
| Soulignement rouge sur `{{ source(...) }}` dans VS Code | VS Code ne comprend pas la syntaxe dbt (Jinja) | Ignorer ; seul `dbt run` fait foi |
| `dbt run` « réussi » mais la vue absente | Mauvais schéma consulté | Les vues sont dans `workspace.default` |
| Problème d'installation de dbt avec Python 3.15 | Version de Python non compatible | Utiliser Python 3.12.10 dans un `.venv` |

---

## 12. Ce qui est fait et ce qui reste

### Les schémas Databricks (nouvelle organisation)

| Schéma | Contenu |
|---|---|
| `bronze_micro`, `bronze_std` | Données brutes |
| `silver_micro`, `silver_std` | Données nettoyées ; `std_rejets`, `refused_files` |
| `intermediate_micro`, `intermediate_std` | Calculs des ventes et retours |
| `gold_micro`, `gold_std` | Faits, dimensions, marts |
| `certified` | Publications certifiées : **la seule source des dashboards** |
| `closure` | Registre de clôture et lignes figées V1 / V2 |
| `default` | Vues T01–T16 (et anciennes tables à nettoyer plus tard) |

### Ajouté depuis la première version du guide

- **Rejets** (`std_rejets`) : lignes de vente non exploitables, avec motif, date de détection et statut (`OUVERT` / `RESOLU`).
- **Suppressions** : `op = D` exclut la ligne des ventes, la réactivation la rétablit.
- **Contrat de fichiers** (`load_incident.py`) : ajout de colonne accepté ; colonne renommée ou texte à la place d'un nombre **refusés** ; migration avec `--migrate`.
- **Fusion client** : `customer_merge_map`, colonne `canonical_customer_id`.
- **Publication certifiée** (`publish.py`) : contrôles, statuts `BLOCKED` / `CERTIFIED` / `CERTIFIED_PARTIAL`, registre, vues `v_*`.
- **Clôture de janvier 2026** : V1 = 481 820,88 EUR, V2 = 481 824,13 EUR (écart +3,25, correction de prix I03).

### Les 12 incidents (données STANDARD)

| Incident | Résultat obtenu | Preuve |
|---|---|---|
| I01 Rejeu | +3 lignes et non +6 | captures |
| I02 Désordre | version 4 conservée, 1 à 4 dans Bronze | captures |
| I03 Correction ancienne | V1 intacte, V2 = +3,25 EUR | captures |
| I04 Référentiel tardif | 2 rejets `OUVERT` puis `RESOLU` | captures |
| I05 Coût rétroactif | coût de P0635 : 3 587,46 → 3 851,10, CA inchangé | `proofs/I05.txt` |
| I06 Retour excessif | 2e retour `REJETE` | `proofs/I06.txt` |
| I07 Rupture de schéma | ajout accepté, 2 fichiers refusés, migration | `proofs/I07*.txt` |
| I08 Suppression/réactivation | 54 027 puis 54 028 lignes | `proofs/I08.txt` |
| I09 Taux manquant | 3 ventes non valorisées, publication `BLOCKED` | `proofs/I09.txt` + captures |
| I10 Panne partielle | la publication interrompue n'est pas visible | captures |
| I11 Fusion client | 5 176 → 5 175 acheteurs, CA inchangé | captures |
| I12 Mesure cassée | publication `BLOCKED` | captures |

**À faire :** copier les captures (dossier `pics`, hors du dépôt) dans `proofs/`, un dossier par incident,
et rédiger une **fiche** par incident (situation, hypothèse, diagnostic, correction, impact, preuve, prévention).
Pour I12, il faut encore montrer l'échec **côté Power BI / dbt Charts**.

### Avancement (estimation, ce n'est pas une note)

| Partie | Points | Fait | Reste |
|---|---|---|---|
| Génération et ingestion | 12 | ~75 % | colonnes Bronze (`row_number`, `record_hash`, payload), un seul script de chargement |
| Modélisation dbt | 18 | ~70 % | trop de modèles, code MICRO/STANDARD dupliqué, macros peu utilisées |
| CDC, historique, incrémental | 15 | ~75 % | prouver que reconstruction, replay ordonné et désordonné donnent le même résultat |
| Qualité et recette | 15 | ~60 % | rejets retours/stock, tests automatiques des 16 cas, compteurs en dur |
| Publication, sécurité, exploitation | 8 | ~65 % | registre de clôture complet, rôles, orchestration, runbook |
| **Power BI et dbt Charts** | 12 | **0 %** | 4 pages, 2 boards, 5 KPI concordants |
| Industrialisation et performance | 6 | ~15 % | script CI, SQLFluff, mesures de performance |
| Cadrage et architecture | 8 | ~25 % | schémas, 3 décisions, dictionnaire, catalogue KPI |
| Analyse de direction et dossier | 6 | 0 % | rapport 20–30 pages, note 2 pages, journal de contribution |
| **Total** | **100** | **~50 %** | **~50 %** |

### Ordre conseillé

1. Power BI : connexion aux vues `certified.v_*`, puis les 4 pages.
2. dbt Charts : 2 boards, puis concordance des 5 KPI.
3. Corriger la qualité : tests T01–T16 sur le même code que STANDARD, compteurs en dur, nombre de modèles.
4. Orchestration, CI locale, SQLFluff, performance.
5. Fiches d'incidents, runbook, documents, rapport, soutenance.

## 13. Limites actuelles (à connaître honnêtement)

- Les 16 cas testent les modèles **MICRO** (`int_sales_lines`), pas la copie STANDARD (`int_std_sales_lines`). Tous ne sont pas vérifiés automatiquement.
- Les tests `std_conservation_*` ont des compteurs **en dur** : avec les incidents chargés, ils vont probablement échouer (pas relancés depuis).
- `std_rejets` ne couvre que les lignes de vente.
- Un taux de change contradictoire est ignoré en Silver ; seul `publish.py` le bloque.
- `--partial` publie avec des ventes non valorisées : le dashboard doit l'afficher.
- Les vues certifiées ne sont pas un contrôle d'accès : les rôles restent à traiter.
- Aucune restitution (Power BI, dbt Charts) pour le moment.

---

## 14. Sécurité et travail en groupe

- **Chaque membre a son propre compte Databricks** (le sujet interdit le partage de compte ou de token).
- Le `.gitignore` exclut : `profiles.yml`, `.user.yml`, `data/`, `.venv/`, `target/`, `logs/`.
- On partage `profiles.yml.example` (modèle **sans secret**) ; chacun le copie en `profiles.yml` et met ses propres valeurs.
- Travail par **branches** Git (par exemple `feature/micro-t01-t16-bronze`), puis pull request et revue avant fusion dans `main`.
- Chaque membre doit pouvoir **expliquer** un modèle métier, un test, une stratégie incrémentale et une mesure du dashboard, même sur une partie écrite par un autre (soutenance : 15 minutes de questions individuelles).

---

## 15. Commandes utiles

```powershell
# Générer les données
python -m generator.run_all
python tools/flatten_for_upload.py        # MICRO à plat pour Databricks
python tools/flatten_standard.py          # STANDARD à plat

# Incidents et publication (depuis la racine)
python tools/load_incident.py I05
python tools/publish.py --partial

# Tests du générateur
pytest

# dbt (depuis le dossier atlas/)
cd atlas
dbt debug --profiles-dir ..               # tester la connexion
dbt run --profiles-dir ..                 # exécuter tous les modèles
dbt run --select t01_ca --profiles-dir .. # exécuter un seul modèle

# Tests dbt (depuis atlas/)
dbt test --profiles-dir ..

# Git
git status
git switch -c feature/nom-de-la-branche
git add <fichiers>
git commit -m "message"
git push -u origin feature/nom-de-la-branche
```

Pour voir un résultat dans Databricks (SQL Editor) :
`SELECT * FROM workspace.default.t01_ca;`

---

## 16. Glossaire

| Terme | Signification |
|---|---|
| **Bronze / Silver / Gold** | Trois couches : brut / nettoyé / prêt pour la direction |
| **Oracle** | Résultat correct connu à l'avance, indépendant du code de production |
| **MICRO / STANDARD** | Petits cas de test / jeu de données complet (≈ 30 000 commandes) |
| **Grain** | Ce que représente **une ligne** d'une table (une commande ? une ligne ? un jour ?) |
| **CDC** | Change Data Capture : les modifications d'un enregistrement arrivent sous forme de versions |
| **`source_version`** | Numéro de version ; le plus élevé gagne |
| **Tombstone** | Enregistrement « supprimé » (`op = D`) |
| **Prorata** | Répartition proportionnelle |
| **Quarantaine** | Donnée mise de côté car non exploitable (ex. taux manquant) |
| **Clôture V1 / V2** | Version publiée à la clôture / version retraitée après correction |
| **Delta** | Format de table utilisé par Databricks |
| **Volume** | Espace de stockage de fichiers dans Databricks |
| **Seed** | Graine du générateur aléatoire : même seed, mêmes données |
| **Manifeste** | Liste des lots (fichiers, nombre de lignes, checksum) |
| **Lineage** | Graphe montrant d'où vient chaque table |

---

## 17. Résumé en cinq phrases

1. Atlas Retail a des chiffres contradictoires ; nous construisons une plateforme fiable.
2. Un générateur Python crée des données avec des erreurs volontaires.
3. Databricks stocke les données brutes (Bronze) ; dbt les transforme et les teste.
4. Nous avons prouvé les règles de calcul sur 16 petits cas, tous conformes aux réponses attendues.
5. Les 12 incidents et la publication certifiée sont faits ; il reste le dashboard, l'industrialisation et le dossier final.

---

## 18. Annexe : liste complète des fichiers

- racine : .env.example, .gitignore, .user.yml, profiles.yml, profiles.yml.example, pyproject.toml, README.md, requirements.txt
- `generator` : __init__.py, anomalies.py, cdc.py, cli.py, config.py, contracts.py, customers.py, finance.py, manifest.py, micro.py, micro_extra.py, refdata.py, run_all.py, sales.py, scenarios.py, stock.py, writers.py
- `oracles` : __init__.py, expected_micro.json, expected_micro_extra.json, invariants.py, reference_calc.py, reference_extra.py
- `tests` : test_anomalies.py, test_cli_micro.py, test_contracts_refdata.py, test_customers.py, test_finance.py, test_invariants.py, test_manifest.py, test_micro.py, test_micro_extra.py, test_run_all.py, test_sales.py, test_scenarios.py, test_stock.py, test_writers.py
- `ingestion` : bronze_micro.sql, bronze_standard.sql
- `tools` : flatten_for_upload.py, flatten_standard.py, load_incident.py, publish.py
- `proofs` : preuves texte des incidents
- Depuis la réorganisation, les modèles sont rangés dans des sous-dossiers `micro/` et `standard/` ; nouveaux : `std_rejets`, `silver_std_customer_merge`, test `std_fusion_client_coherente`, macro `generate_schema_name`
- `atlas` : .gitignore, dbt_project.yml, README.md, analyses/.gitkeep, seeds/.gitkeep, snapshots/.gitkeep, snapshots/snap_crm_customers.yml
- `atlas/macros` : .gitkeep, normalize_text.sql, test_no_period_overlap.sql, to_eur.sql
- `atlas/models` : staging/_sources.yml, silver/schema_std.yml, gold/schema.yml, gold/_marts.yml, macros/.gitkeep
- `atlas/models/silver (.sql)` : silver_budgets, silver_crm_customers, silver_customer_segment_events, silver_fx_rates, silver_opening_stock, silver_orders, silver_order_lines, silver_product_versions, silver_returns, silver_stock_movements, silver_std_budgets, silver_std_calendar, silver_std_campaign_spend, silver_std_customers, silver_std_fx_rates, silver_std_opening_stock, silver_std_orders, silver_std_order_lines, silver_std_product_versions, silver_std_returns, silver_std_segment_events, silver_std_stock_movements, silver_std_stores
- `atlas/models/intermediate (.sql)` : int_returns, int_sales_lines, int_std_returns, int_std_sales_lines
- `atlas/models/gold (.sql)` : dim_campagne, dim_canal, dim_client, dim_client_hist, dim_customer_segment_hist, dim_date, dim_magasin, dim_product_hist, dim_produit, fct_std_budget_vs_reel, fct_std_marketing, fct_std_stock_journalier, fct_std_ventes_retours, fct_ventes_retours, mart_clients_recurrents, mart_couverture_stock, mart_croissance, mart_panier_moyen, mart_qualite, mart_rentabilite, mart_taux_retour
- `atlas/models/recette_micro (.sql)` : t01_ca, t02_retour, t03_retour_perdu, t04_ca, t05_stock, t06_annulation, t07_cdc, t08_budget, t09_validite, t10_taux_hors_delai, t11_arrondi, t12_segment, t13_partiel, t14_chevauchement, t15_suppression, t16_cloture
- `atlas/tests` : .gitkeep
- `atlas/tests (.sql)` : assert_client_hist_sans_chevauchement, assert_croissance_grain_unique, assert_mart_ca_conserve, assert_produit_une_version_courante, assert_rentabilite_grain_unique, assert_stock_conserve, assert_taux_marge_null_si_ca_negatif, assert_taux_retour_entre_0_et_1, dim_product_hist_sk_unique, fct_std_ventes_retours_grain, fct_ventes_retours_grain, oracle_blocked_cases, oracle_fct_micro, oracle_int_sales_micro, oracle_returns_micro, oracle_segment_micro, oracle_snapshot_crm, std_budget_conservation, std_conservation_gold, std_conservation_silver, std_retours_pas_excessifs, test_macros_unit

---

## 19. Annexe : générateur et oracles, fichier par fichier

### `generator/`

| Fichier | Rôle |
|---|---|
| `cli.py` | commande de génération |
| `run_all.py` | génère tout et vérifie |
| `config.py` | paramètres : magasins, période, profils, seed |
| `contracts.py` | colonnes, types, clés et nullabilité des sources |
| `refdata.py` | magasins, catalogue produits, calendrier |
| `customers.py` | clients et changements de segment |
| `sales.py` | commandes, lignes, retours, allocation de la remise |
| `stock.py` | stock d'ouverture, mouvements, comptages |
| `finance.py` | taux de change, budgets, dépenses marketing |
| `cdc.py` | format CDC et règle de la version la plus élevée |
| `anomalies.py` | les 15 anomalies |
| `scenarios.py` | les 12 incidents |
| `micro.py`, `micro_extra.py` | cas T01–T10 et T11–T16 |
| `writers.py` | écriture des fichiers et checksum |
| `manifest.py` | écriture et vérification du manifeste |
| `__init__.py` | déclare le package |

### `oracles/`

| Fichier | Rôle |
|---|---|
| `expected_micro.json` | attendus T01–T10 |
| `expected_micro_extra.json` | attendus T11–T16 |
| `reference_calc.py` | calculatrice indépendante |
| `reference_extra.py` | calculatrice des cas complémentaires |
| `invariants.py` | vérifie les règles métier et le manifeste sur les fichiers |

---

## 20. Annexe : les 15 anomalies

| Code | Anomalie | Sévérité |
|---|---|---|
| A01 | doublon identique | AVERTISSEMENT |
| A02 | doublon conflictuel | CRITIQUE |
| A03 | ligne sans order_id | ERREUR LIGNE |
| A04 | date impossible | ERREUR LIGNE |
| A05 | prix mal formé | ERREUR LIGNE |
| A06 | produit inconnu | AVERTISSEMENT |
| A07 | devise USD sans taux | ERREUR LIGNE |
| A08 | taux CHF manquants | CRITIQUE |
| A09 | correction ancienne | AVERTISSEMENT |
| A10 | version 3 avant version 2 | AVERTISSEMENT |
| A11 | suppression | AVERTISSEMENT |
| A12 | suppression puis réactivation | AVERTISSEMENT |
| A13 | nouvelle colonne return_reason | AVERTISSEMENT |
| A14 | retour excessif | CRITIQUE |
| A15 | stock négatif | AVERTISSEMENT |
