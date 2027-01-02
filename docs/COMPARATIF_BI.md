# Power BI et dbt Charts : comparaison

Les deux lisent les mêmes vues `workspace.certified.v_*`. Concordance : `proofs/concordance_kpi.csv`.

| | Power BI | dbt Charts |
|---|---|---|
| **Construction** | À la souris, sous Windows | Fichiers YAML et SQL |
| **Logique** | Modèle en étoile, relations, mesures DAX réutilisables | Une requête SQL par graphique |
| **Exploration** | Filtres croisés, détail au clic | Filtres prévus à l'avance |
| **Données** | Copie importée, à actualiser | Lues au moment de l'affichage |
| **Revue dans Git** | `.pbix` binaire : aucune différence lisible | Chaque changement se relit ligne par ligne |
| **Contrôle automatique** | Manuel | `dct validate`, lancé par la CI |
| **Partage** | PDF, ou Power BI Service avec licence | PDF ou HTML par commande |

## Ce que nous avons appris

- **Une relation fausse ne donne pas d'erreur.** `fct_marketing` était reliée par `mois`, du texte, au lieu de `date_mois` : les cartes étaient vides, sans message.
- **Un total automatique peut être faux.** Power BI additionnait V1 et V2 dans le tableau des clôtures. Nous avons retiré ce total.
- **Un clic filtre toute la page.** Sélectionner la colonne WEB changeait le panier moyen de 424,78 à 429,77.
- **Un ratio se vérifie.** Le premier ROAS, 10,0, comptait du revenu sans dépense. Corrigé : 0,57.

## Notre choix

Power BI pour la direction, qui explore. dbt Charts pour le suivi de la qualité, qui doit être relu et reproduit à l'identique.
