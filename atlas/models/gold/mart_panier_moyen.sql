{{ config(materialized='table') }}

-- Grain : mois x pays x canal (ventes avant retours)
select
    cast(date_trunc('month', f.event_date) as date) as mois,
    m.country, f.channel,
    sum(f.ca_eur) as ventes_avant_retours,
    count(distinct f.order_id) as nb_commandes,
    sum(f.ca_eur) / nullif(count(distinct f.order_id), 0) as panier_moyen
from {{ ref('fct_std_ventes_retours') }} f
left join {{ ref('dim_magasin') }} m on m.store_id = f.store_id
where f.return_id is null and f.ca_eur is not null and f.qty_event > 0
group by all
