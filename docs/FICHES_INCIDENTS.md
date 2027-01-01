# Fiches d'incidents I01 à I12

Résultats issus des exécutions Databricks de l'équipe (`proofs/` et `PROJECT_GUIDE.md`).
Les captures citées sont hors du dépôt : copiez-les dans le dossier indiqué.

## I01 - Rejeu

| | |
|---|---|
| **Situation** | Le même lot de ventes est chargé deux fois. |
| **Hypothèse** | Un rechargement ne doit changer ni les clés ni les totaux. |
| **Diagnostic** | `INSERT INTO` ajoute les lignes une seconde fois dans Bronze. |
| **Correction** | Silver garde une ligne par clé métier (`row_number` sur la version) et le `merge` incrémental ignore une version déjà connue. |
| **Impact** | +3 lignes de vente au lieu de +6. |
| **Preuve** | Captures à copier dans `proofs/I01/`. |
| **Prévention** | Test `std_incremental_egale_reconstruction`. |

## I02 - Versions dans le désordre

| | |
|---|---|
| **Situation** | La version 4 arrive avant la version 3. |
| **Hypothèse** | La version la plus élevée gagne, pas la dernière arrivée. |
| **Diagnostic** | La version 3 est reçue après la 4 pour la ligne `O024193 / L2`. |
| **Correction** | Le modèle incrémental refuse une version inférieure ou égale à celle déjà stockée. |
| **Impact** | Version 4 conservée (prix 389,82) ; les versions 1 à 4 restent dans Bronze. |
| **Preuve** | Captures à copier dans `proofs/I02/`. |
| **Prévention** | Test `std_incremental_egale_reconstruction`, cas T07. |

## I03 - Correction ancienne

| | |
|---|---|
| **Situation** | Une facture de janvier 2026 est corrigée en septembre. |
| **Hypothèse** | Une clôture publiée est immuable. |
| **Diagnostic** | Le nouveau prix change un mois déjà clôturé. |
| **Correction** | V1 reste figée dans `closure.lines` ; V2 est ajoutée à côté. |
| **Impact** | CA net de janvier : V1 481 820,88 EUR, V2 481 824,13 EUR, soit +3,25 EUR. |
| **Preuve** | Captures à copier dans `proofs/I03/`. |
| **Prévention** | Cas T16. Ne jamais modifier une ligne de `closure.lines`. |

## I04 - Référentiel tardif

| | |
|---|---|
| **Situation** | Un produit et un client arrivent après leurs factures. |
| **Hypothèse** | La vente est conservée mais pas valorisée. |
| **Diagnostic** | Aucune version de produit valable à la date de facture. |
| **Correction** | Rejet `VERSION_PRODUIT_INVALIDE`, puis résolution automatique quand le produit arrive. |
| **Impact** | 2 rejets passés de `OUVERT` à `RESOLU`, aucune vente perdue. |
| **Preuve** | Captures à copier dans `proofs/I04/`. |
| **Prévention** | Table `std_rejets`, avec statut. |

## I05 - Coût rétroactif

| | |
|---|---|
| **Situation** | Un coût du produit P0635, valable depuis le 15/01/2026, arrive en retard. |
| **Hypothèse** | Seules les ventes concernées changent, et seulement leur coût. |
| **Diagnostic** | L'historique de coût est découpé autrement : 2 périodes deviennent 3. |
| **Correction** | Ventes et retours recalculés avec la version valable à la date de facture. |
| **Impact** | Coût de P0635 : 3 587,46 à 3 851,10 EUR. CA inchangé (8 287,57 EUR). |
| **Preuve** | `proofs/I05.txt` |
| **Prévention** | Détection des chevauchements (`has_overlap`), cas T09 et T14. |

## I06 - Retour excessif

| | |
|---|---|
| **Situation** | Deux retours dépassent ensemble la quantité vendue (`O015026 / L1`). |
| **Hypothèse** | On ne rembourse pas plus que ce qui a été facturé. |
| **Diagnostic** | Quantité retournée 2, quantité facturée 1. |
| **Correction** | Cumul des retours par ligne : le retour qui dépasse est `REJETE`. |
| **Impact** | R910001 accepté (-30,75 EUR), R910002 rejeté. |
| **Preuve** | `proofs/I06.txt` |
| **Prévention** | Test `std_retours_pas_excessifs` ; rejet visible dans `std_rejets`. |

## I07 - Rupture de schéma

| | |
|---|---|
| **Situation** | Une colonne est ajoutée, une autre renommée, puis un type devient incompatible. |
| **Hypothèse** | Un ajout est accepté ; une rupture exige une migration. |
| **Diagnostic** | `unit_price_ht` devient `unit_price` (B0003) ; un texte remplace un nombre (B0004). |
| **Correction** | Contrat de colonnes dans `load_incident.py`, migration explicite avec `--migrate`. |
| **Impact** | B0002 chargé, B0003 et B0004 refusés, puis B0003 chargé après migration. |
| **Preuve** | `proofs/I07.txt`, `proofs/I07_migrated.txt` |
| **Prévention** | Table `refused_files`. |

## I08 - Suppression puis réactivation

| | |
|---|---|
| **Situation** | Une ligne est supprimée (v5) puis réinsérée (v6). |
| **Hypothèse** | `op = D` retire la vente sans effacer l'historique. |
| **Diagnostic** | Ligne `O022534 / L2`. |
| **Correction** | Une ligne supprimée n'est plus une vente ; la version 6 la rétablit. |
| **Impact** | 54 027 ventes, puis 54 028. |
| **Preuve** | `proofs/I08.txt` |
| **Prévention** | Cas T15. |

## I09 - Taux manquant

| | |
|---|---|
| **Situation** | Des ventes n'ont aucun taux de change dans les 7 jours. |
| **Hypothèse** | Pas de taux valable, pas de montant certifié en EUR. |
| **Diagnostic** | 3 ventes `TAUX_MANQUANT`, dont une facturée en EUR avec un coût en CHF. |
| **Correction** | Montant source conservé, publication bloquée sauf accord explicite (`--partial`). |
| **Impact** | 3 ventes non valorisées, statut `BLOCKED` puis `CERTIFIED_PARTIAL`. |
| **Preuve** | `proofs/I09.txt` et captures à copier dans `proofs/I09/`. |
| **Prévention** | Le nombre de ventes non valorisées est affiché dans les tableaux de bord. |

## I10 - Panne partielle

| | |
|---|---|
| **Situation** | L'exécution s'arrête au milieu de la publication. |
| **Hypothèse** | Le lecteur ne voit jamais une publication à moitié copiée. |
| **Diagnostic** | 3 tables copiées sur 12 avant l'arrêt. |
| **Correction** | Les vues `v_*` ne lisent que la dernière publication inscrite au registre, et l'inscription est faite en dernier. |
| **Impact** | La publication interrompue est invisible. Reprise : relancer la commande. |
| **Preuve** | Captures à copier dans `proofs/I10/`. |
| **Prévention** | `run_pipeline.py` s'arrête à la première erreur. |

## I11 - Fusion client

| | |
|---|---|
| **Situation** | Deux identifiants désignent le même client. |
| **Hypothèse** | Le nombre de clients change, pas le CA. |
| **Diagnostic** | La correspondance arrive tard (`customer_merge_map`). |
| **Correction** | Colonne `canonical_customer_id`, identifiant source conservé. |
| **Impact** | 5 176 acheteurs, puis 5 175. CA inchangé. |
| **Preuve** | Captures à copier dans `proofs/I11/`. |
| **Prévention** | Test `std_fusion_client_coherente`. |

## I12 - Mesure cassée

| | |
|---|---|
| **Situation** | Une colonne d'un mart certifié est renommée. |
| **Hypothèse** | Un tableau de bord ne doit pas lire un mart cassé. |
| **Diagnostic** | `panier_moyen` devient `panier_moyen_v2`. |
| **Correction** | Contrat de colonnes dans `publish.py` : publication `BLOCKED`, l'ancienne version reste en ligne. |
| **Impact** | Aucun chiffre faux affiché. |
| **Preuve** | Captures à copier dans `proofs/I12/`, puis preuve côté consommateur (ci-dessous). |
| **Prévention** | Contrat de colonnes et `dct render`. |

## I12 : preuve côté dbt Charts

Pendant que la colonne est renommée dans Gold (étape 13 de `SETUP.md`) :

1. Copiez `charts/direction.yml` en `charts/i12_test.yml`.
2. Dans la copie, remplacez `certified.v_mart_panier_moyen` par `gold_std.mart_panier_moyen`.
3. Lancez `dct render charts/i12_test.yml --format text`.

Attendu : une erreur sur la requête `panier`, colonne `panier_moyen` introuvable.
Avec `charts/direction.yml`, inchangé, tout s'affiche : les vues certifiées ont protégé le lecteur.
Supprimez ensuite `charts/i12_test.yml`. Faites la même capture dans Power BI.
