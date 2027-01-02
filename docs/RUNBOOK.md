# Runbook : exploiter la plateforme

Toutes les commandes se lancent à la racine, `.venv` activé.

## Exécution normale

```powershell
python tools/run_pipeline.py             # refuse de publier s'il reste une vente non valorisée
python tools/run_pipeline.py --partial   # accepte, avec le statut CERTIFIED_PARTIAL
```

Ordre : `dbt seed`, `dbt run`, `dbt snapshot`, `dbt test`, `publish.py`. Le script s'arrête à la première erreur :
si un test échoue, rien n'est publié. Durées et modèles les plus lents : `logs/pipeline.jsonl`.

## Que faire si...

| Message | Cause probable | Action |
|---|---|---|
| `Invalid access token`, `401`, `403` | Jeton expiré ou faux | Créer un jeton dans Databricks, le mettre dans `profiles.yml`, lancer `dbt debug` |
| `CF_PATH_DOES_NOT_EXIST` ou aucun fichier trouvé | Fichier manquant dans le volume | `python -m generator.run_all`, puis recharger le lot |
| `REFUSED` au chargement | Schéma cassé (I07) | Lire la raison, puis `--migrate` si la migration est prévue |
| Quota épuisé, warehouse arrêté | Limite de Free Edition | Attendre le renouvellement ; utiliser les PDF et le `.pbix` |
| `FAILED at run` | Modèle en erreur ou connexion coupée | Lire l'erreur dbt, corriger, relancer |
| `FAILED at test` | Donnée ou règle incorrecte | `dbt test --select nom_du_test` ; ne pas publier à la main |
| `BLOCKED ... sales not valued` | Taux de change manquant (I09) | Charger le taux, ou accepter avec `--partial` |
| `BLOCKED conflicting duplicates` | Même clé et même version, valeurs différentes (A02) | Demander à la source quelle ligne est la bonne |
| `BLOCKED conflicting exchange rates` | Deux taux pour un même jour | Corriger la source, recharger |
| `BLOCKED columns changed` | Colonne renommée dans Gold (I12) | Remettre la colonne, ou prévoir une migration |
| Avertissement `alerte_stock_negatif` | Mouvement manquant ou erroné | Vérifier le produit et le magasin. Ne bloque pas |
| Arrêt pendant la publication (I10) | Panne | Relancer : l'ancienne publication est restée en ligne |

## Consulter les rejets

```sql
select source_name, reason, resolution_status, count(*) as nb
from workspace.silver_std.std_rejets
group by all order by nb desc;
```

## Revenir à la publication précédente

```sql
select publication_id, certified_at, status
from workspace.certified.register
where status like 'CERTIFIED%' order by certified_at desc;

-- Retirer la dernière publication du registre : les vues montrent alors la précédente.
update workspace.certified.register
set status = 'WITHDRAWN'
where publication_id = 'P_A_REMPLACER';
```

## Droits de lecture (à tester avec un second utilisateur)

```sql
grant use catalog on catalog workspace to `lecteurs_bi`;
grant use schema on schema workspace.certified to `lecteurs_bi`;
grant select on view workspace.certified.v_mart_rentabilite to `lecteurs_bi`;
-- répéter pour chaque vue v_* ; ne rien donner sur bronze, silver, gold ni closure
```

`lecteurs_bi` est un nom d'exemple : le groupe doit exister dans votre espace Databricks.

## Corriger un lot

Ne modifiez jamais une ligne de Bronze. Chargez un nouveau lot avec un `source_version` plus élevé : il remplace l'ancien dans Silver, et l'ancien reste archivé.

## Reconstruire ou restaurer : deux choses différentes

| | Reconstruire les marts | Restaurer une publication |
|---|---|---|
| **But** | Recalculer avec les règles actuelles | Remontrer un résultat déjà certifié |
| **Commande** | `run_pipeline.py --full-refresh` | `update ... 'WITHDRAWN'`, ci-dessus |
| **Archives de clôture** | Intactes | Intactes |

Aucun script n'efface `closure.lines`, `closure.register` ni l'historique de `std_rejets`.

## Ordonnancement

Un lot par jour, lancé par l'exploitant après réception des fichiers. Après un échec : corriger, puis relancer la même commande. Les fichiers déjà chargés sont ignorés, donc relancer ne crée pas de doublon.

## Produire les preuves

```powershell
python tools/preuves.py snapshot      # trois états du CRM, deux changements
python tools/preuves.py trace         # lignes brutes : numéro, empreinte, contenu
python tools/preuves.py convergence   # incrémental, replay, reconstruction : mêmes données
python tools/preuves.py conservation  # devenir de chaque ligne brute
```

`convergence` reconstruit la chaîne STANDARD : lancez-la quand personne n'utilise la plateforme.

## Performance

```powershell
python tools/mesure_performance.py
```

Compare reconstruction complète et exécution incrémentale, et écrit `proofs/performance.csv`.
