# Runbook : exploiter la plateforme

Toutes les commandes se lancent à la racine, `.venv` activé.

## Exécution normale

```powershell
python tools/run_pipeline.py             # refuse de publier s'il reste une vente non valorisée
python tools/run_pipeline.py --partial   # accepte, avec le statut CERTIFIED_PARTIAL
```

Ordre : `dbt run`, `dbt snapshot`, `dbt test`, `publish.py`. Le script s'arrête à la première erreur :
si un test échoue, rien n'est publié. Durées et modèles les plus lents : `logs/pipeline.jsonl`.

## Que faire si...

| Message | Cause probable | Action |
|---|---|---|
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

## Snapshot du CRM

Le test `oracle_snapshot_crm` attend un client `SNAP` passé par GOLD, PLATINUM puis VIP.
Ces trois états ont été insérés à la main et leur SQL n'est pas dans le dépôt.
Sur un compte neuf, ce test échouera tant que ces états n'auront pas été rejoués, avec un
`dbt run --select silver_crm_customers` puis un `dbt snapshot` après chacun.

## Performance

```powershell
python tools/mesure_performance.py
```

Compare reconstruction complète et exécution incrémentale, et écrit `proofs/performance.csv`.
