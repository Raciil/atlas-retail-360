# Dictionnaire des données certifiées

Toutes ces vues sont dans `workspace.certified`. Chacune a aussi une colonne `publication_id`.

## v_dim_campagne

| Colonne | Type | Signification |
|---|---|---|
| `campaign_id` | texte | Campagne |

## v_dim_canal

| Colonne | Type | Signification |
|---|---|---|
| `channel` | texte | Canal : STORE ou WEB |

## v_dim_client

| Colonne | Type | Signification |
|---|---|---|
| `customer_id` | texte | Client, identifiant source |
| `country` | texte | Pays |
| `segment_courant` | texte | Segment actuel du client |
| `signup_date` | date | Date d'inscription |

## v_dim_date

| Colonne | Type | Signification |
|---|---|---|
| `comparable_day` | texte | Jour de référence un an avant |
| `calendar_date` | date | Date |
| `month` | entier | Mois (1 à 12) |
| `quarter` | entier | Trimestre |
| `year` | entier | Année |
| `year_month` | texte | Mois (AAAA-MM) |
| `day_of_week` | entier | Jour de la semaine, 1 = lundi |
| `is_weekend` | vrai/faux | Samedi ou dimanche |

## v_dim_magasin

| Colonne | Type | Signification |
|---|---|---|
| `store_id` | texte | Magasin |
| `country` | texte | Pays |
| `timezone` | texte | Fuseau horaire |
| `opening_date` | date | Date d'ouverture |
| `closing_date` | date | Date de fermeture, vide si ouvert |
| `label` | texte | Nom |

## v_dim_produit

| Colonne | Type | Signification |
|---|---|---|
| `product_sk` | texte | Clé de la version de produit |
| `product_id` | texte | Produit |
| `effective_from` | date | Début de validité, inclus |
| `effective_to` | date | Fin de validité, exclue |
| `family_id` | texte | Famille au moment de la vente |
| `label` | texte | Nom |
| `unit_cost` | décimal | Coût unitaire |
| `cost_currency` | texte | Devise du coût |
| `updated_at` | horodatage | Dernière mise à jour source |
| `file_name` | texte | Fichier d'origine |
| `has_overlap` | vrai/faux | Période qui en chevauche une autre |
| `is_current` | vrai/faux | Version actuelle |

## v_fct_std_budget_vs_reel

| Colonne | Type | Signification |
|---|---|---|
| `budget_month` | texte | Mois du budget (AAAA-MM) |
| `country` | texte | Pays |
| `channel` | texte | Canal : STORE ou WEB |
| `family_id` | texte | Famille au moment de la vente |
| `ca_net` | décimal | CA net en EUR |
| `marge` | décimal | Marge en EUR |
| `budget_ca_eur` | décimal | Budget de CA en EUR |
| `budget_margin_eur` | décimal | Budget de marge en EUR |
| `atteinte_ca` | décimal | CA net / budget |

## v_fct_std_marketing

| Colonne | Type | Signification |
|---|---|---|
| `mois` | texte | Mois |
| `campaign_id` | texte | Campagne |
| `country` | texte | Pays |
| `revenu_attribue` | décimal | CA net des commandes liées à la campagne |
| `depense_eur` | décimal | Dépense en EUR |
| `nb_non_valorise` | entier | Lignes sans taux de change |
| `roas` | décimal | Revenu attribué / dépense |

## v_fct_std_stock_journalier

| Colonne | Type | Signification |
|---|---|---|
| `product_id` | texte | Produit |
| `store_id` | texte | Magasin |
| `stock_date` | date | Jour |
| `mouvement_jour` | décimal | Somme des mouvements du jour |
| `stock_fin_jour` | décimal | Stock en fin de journée |
| `is_rupture` | vrai/faux | Stock nul ou négatif, magasin ouvert |

## v_fct_std_ventes_retours

| Colonne | Type | Signification |
|---|---|---|
| `event_type` | texte | VENTE ou RETOUR |
| `event_key` | texte | Clé unique de l'événement |
| `order_id` | texte | Commande |
| `line_id` | texte | Ligne de commande |
| `return_id` | texte | Retour, vide pour une vente |
| `event_date` | date | Date locale de facture ou de retour |
| `sale_date` | date | Date de la vente d'origine |
| `product_id` | texte | Produit |
| `family_id` | texte | Famille au moment de la vente |
| `store_id` | texte | Magasin |
| `channel` | texte | Canal : STORE ou WEB |
| `customer_id` | texte | Client, identifiant source |
| `campaign_id` | texte | Campagne |
| `currency` | texte | Devise d'origine |
| `qty_event` | décimal | Quantité vendue ou retournée |
| `ca_eur` | décimal | Effet sur le CA net, en EUR ; négatif pour un retour |
| `cost_eur` | décimal | Effet sur le coût, en EUR |
| `status` | texte | VALORISE, NON_VALORISE, ACCEPTE ou REJETE |
| `reason` | texte | Motif si non valorisé ou rejeté |
| `canonical_customer_id` | texte | Client après fusion des doublons |

## v_mart_clients_recurrents

| Colonne | Type | Signification |
|---|---|---|
| `mois` | date | Mois observé |
| `clients_identifies` | entier | Clients identifiés acheteurs du mois |
| `clients_recurrents` | entier | Clients avec une vente antérieure au mois |
| `part_recurrents` | décimal | Clients récurrents / clients identifiés |
| `part_commandes_anonymes` | décimal | Part des commandes sans client identifié |

## v_mart_couverture_stock

| Colonne | Type | Signification |
|---|---|---|
| `product_id` | texte | Produit |
| `store_id` | texte | Magasin |
| `stock_date` | date | Dernier jour du mois |
| `stock_fin_jour` | décimal | Stock en fin de journée |
| `sortie_moyenne_28j` | décimal | Quantité vendue sur 28 jours / 28 |
| `couverture_jours` | décimal | Stock positif / sortie moyenne ; null sans sortie |

## v_mart_croissance

| Colonne | Type | Signification |
|---|---|---|
| `mois` | date | Mois N |
| `country` | texte | Pays |
| `ca_n` | décimal | CA net du mois N, en EUR |
| `ca_n1` | décimal | CA net des jours comparables N-1 ; null sans année de référence |
| `croissance` | décimal | ca_n / ca_n1 - 1 ; null sans référence positive |

## v_mart_panier_moyen

| Colonne | Type | Signification |
|---|---|---|
| `mois` | date | Mois de vente |
| `country` | texte | Pays du magasin |
| `channel` | texte | Canal de vente |
| `ventes_avant_retours` | décimal | Ventes nettes avant retours, en EUR |
| `nb_commandes` | entier | Commandes distinctes avec une facture éligible |
| `panier_moyen` | décimal | Ventes avant retours / nombre de commandes |

## v_mart_qualite

| Colonne | Type | Signification |
|---|---|---|
| `mois` | date | Mois de l'événement |
| `status` | texte | Statut de valorisation |
| `reason` | texte | Motif du statut |
| `currency` | texte | Devise d'origine |
| `nb_lignes` | entier | Nombre de lignes |
| `nb_non_valorise` | entier | Lignes sans montant en EUR |
| `montant_source_non_valorise` | décimal | Montant non valorisé des ventes, en devise d'origine, avant remise commande |

## v_mart_rentabilite

| Colonne | Type | Signification |
|---|---|---|
| `mois` | date | Mois de l'événement (vente ou retour) |
| `country` | texte | Pays du magasin |
| `store_id` | texte | Magasin |
| `channel` | texte | Canal de vente |
| `family_id` | texte | Famille de produits |
| `ca_net` | décimal | Ventes HT nettes de remises moins remboursements acceptés, en EUR |
| `cout_net` | décimal | Coût des ventes moins coût des retours remis en stock, en EUR |
| `marge` | décimal | CA net - coût net, en EUR |
| `taux_marge` | décimal | Marge / CA net ; null si CA net <= 0 |
| `ca_retours` | décimal | Effet des retours sur le CA, en EUR |
| `nb_non_valorise` | entier | Nombre de lignes sans montant en EUR |

## v_mart_taux_retour

| Colonne | Type | Signification |
|---|---|---|
| `mois_vente` | date | Mois de la vente d'origine |
| `family_id` | texte | Famille de produits |
| `qte_facturee` | décimal | Quantité facturée de la cohorte |
| `qte_retournee` | décimal | Quantité retournée acceptée |
| `taux_retour` | décimal | Quantité retournée / quantité facturée |
| `date_arret` | date | Date d'arrêt des retours |
