{{ config(materialized='table') }}

-- Grain : mois x pays x magasin x canal x famille
select
    cast(date_trunc('month', f.event_date) as date) as mois,
    m.country, f.store_id, f.channel, f.family_id,
    sum(f.ca_eur) as ca_net,
    sum(f.cost_eur) as cout_net,
    sum(f.ca_eur) - sum(f.cost_eur) as marge,
    case when sum(f.ca_eur) > 0
         then (sum(f.ca_eur) - sum(f.cost_eur)) / sum(f.ca_eur) end as taux_marge,
    sum(case when f.return_id is not null then f.ca_eur else 0 end) as ca_retours,
    count_if(f.ca_eur is null) as nb_non_valorise
from {{ ref('fct_std_ventes_retours') }} f
left join {{ ref('dim_magasin') }} m on m.store_id = f.store_id
group by all
