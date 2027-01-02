# Catalogue des KPI

Période de référence : septembre 2024 à août 2026. Montants HT en EUR.
Les colonnes « Valeur » correspondent aux données seed 42, avec les incidents I01 à I09 et I11.

| KPI | Définition | Source certifiée | Grain | Valeur |
|---|---|---|---|---|
| **CA net** | Ventes facturées nettes de remises, moins les retours acceptés | `v_mart_rentabilite.ca_net` | mois, pays, magasin, canal, famille | 10 493 656,23 EUR |
| **Marge** | CA net moins coût net. Le coût d'un retour n'est récupéré que s'il est remis en stock | `v_mart_rentabilite.marge` | idem | 2 800 043,80 EUR |
| **Taux de marge** | Marge / CA net. Vide si le CA net est nul ou négatif | `v_mart_rentabilite` | idem | 26,68 % |
| **Croissance comparable** | CA des mêmes magasins sur des jours comparables, N / N-1 - 1 | `v_mart_croissance` | mois, pays | -5,14 % |
| **Atteinte du budget** | CA net / budget, au grain du budget | `v_fct_std_budget_vs_reel` | mois, pays, canal, famille | 159,19 % |
| Panier moyen | Ventes avant retours / commandes facturées | `v_mart_panier_moyen` | mois, pays, canal | |
| Taux de retour | Quantité retournée / quantité facturée, par mois de vente, arrêté au 31/08/2026 | `v_mart_taux_retour` | mois de vente, famille | 5,51 % |
| Taux de rupture | Jours à stock nul ou négatif / jours où le magasin est ouvert | `v_fct_std_stock_journalier` | produit, magasin, jour | 9,7 % |
| Couverture de stock | Stock / sortie moyenne sur 28 jours | `v_mart_couverture_stock` | produit, magasin, fin de mois | |
| ROAS | Revenu attribué / dépense, sur les seuls mois et pays où la campagne a une dépense. Vide si la dépense est nulle ou absente | `v_fct_std_marketing` | mois, campagne, pays | 0,57 |
| Clients récurrents | Clients du mois ayant déjà acheté avant ce mois | `v_mart_clients_recurrents` | mois | |

## Erreurs à éviter

- **Additionner des taux.** On additionne le haut et le bas, puis on divise.
- **Joindre le budget aux ventes, puis l'additionner.** Il serait compté plusieurs fois (cas T08).
- **Additionner un stock dans le temps.** On prend le dernier jour.
- **Lire le taux de retour du dernier mois.** Ses retours ne sont pas encore tous arrivés.
- **Diviser tout le revenu attribué par la dépense.** 94 % de ce revenu tombe dans un mois ou un pays sans dépense : le ROAS passerait de 0,57 à 10,0.
