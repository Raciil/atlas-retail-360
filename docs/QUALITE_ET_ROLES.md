# Matrice des contrôles et des rôles

## Contrôles

| Famille | Contrôle | Sévérité | Responsable | Action si échec | Où est le résultat |
|---|---|---|---|---|---|
| Structure | Colonnes et types des fichiers (`load_incident.py`) | CRITIQUE | Exploitant | Fichier refusé, migration explicite | `refused_files`, `proofs/I07.txt` |
| Structure | Colonnes des marts (`publish.py`) | CRITIQUE | Développeur | Publication bloquée | `certified.register`, `proofs/I12.txt` |
| Clés | Doublon conflictuel : même clé, même version, valeurs différentes | CRITIQUE | Exploitant | Publication bloquée, question à la source | `std_rejets` |
| Clés | `order_id`, `line_id`, `return_id`, `movement_id` non vides et uniques | CRITIQUE | Développeur | Pipeline arrêté | `dbt test` |
| Référentiels | Version de produit valable à la date de facture | ERREUR LIGNE | Exploitant | Vente en attente jusqu'à l'arrivée du produit | `std_rejets`, `proofs/I04.txt` |
| Valeurs | Taux de change dans les 7 jours | ERREUR LIGNE | Finance | Montant non valorisé ; publication bloquée sauf `--partial` | `std_rejets`, `proofs/I09.txt` |
| Valeurs | Deux taux pour un même jour | CRITIQUE | Finance | Publication bloquée | `certified.register` |
| Valeurs | Retour supérieur à la vente | ERREUR LIGNE | Logistique | Retour rejeté | `std_rejets`, `proofs/I06.txt` |
| Valeurs | Stock négatif | AVERTISSEMENT | Logistique | Vérifier le mouvement | `alerte_stock_negatif` |
| Temporalité | Périodes de validité sans chevauchement | CRITIQUE | Développeur | Valorisation bloquée | `no_period_overlap` |
| Conservation | CA des marts égal au CA du fait | CRITIQUE | Développeur | Pipeline arrêté | `assert_mart_ca_conserve` |
| Conservation | Chaque ligne brute a un seul devenir | CRITIQUE | Développeur | Chercher la ligne | `proofs/conservation_lots.csv` |
| Complétude | Aucune clé perdue entre Bronze, Silver et Gold | CRITIQUE | Développeur | Pipeline arrêté | `std_conservation_*` |
| Complétude | Incrémental égal à une reconstruction | CRITIQUE | Développeur | Reconstruire | `proofs/convergence.csv` |

Les responsables sont des rôles proposés, à confirmer.

## Rôles

| Rôle | Bronze | Silver, Gold | Certified | Clôture | Publier |
|---|---|---|---|---|---|
| Développeur | lecture | écriture | lecture | lecture | non |
| Exploitant | écriture | écriture par dbt | écriture par script | ajout seulement | oui |
| Analyste | non | lecture | lecture | lecture | non |
| Direction | non | non | lecture des vues `v_*` | par les vues | non |

**Ce qui est vraiment en place :** des schémas séparés et des vues certifiées, sans `email_synthetic`.
**Pourquoi cela ne suffit pas :** une vue limite ce qu'on montre, pas ce qu'on a le droit de lire. Avec un seul compte, le même utilisateur possède tout et peut lire Bronze. Il faudrait des groupes et des droits `GRANT`, testés avec un second utilisateur.
