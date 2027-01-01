{{ config(materialized='table') }}

-- Grain : mois (fenetre d'observation = le mois)
with achats as (
    select cast(date_trunc('month', sale_date) as date) as mois,
           canonical_customer_id as customer_id, order_id, sale_date
    from {{ ref('fct_std_ventes_retours') }}
    where return_id is null and ca_eur is not null and qty_event > 0
),
premier as (
    select customer_id, min(sale_date) as premiere_vente
    from achats
    where customer_id is not null
    group by customer_id
)
select a.mois,
       count(distinct a.customer_id) as clients_identifies,
       count(distinct case when p.premiere_vente < a.mois then a.customer_id end) as clients_recurrents,
       count(distinct case when p.premiere_vente < a.mois then a.customer_id end)
         / nullif(count(distinct a.customer_id), 0) as part_recurrents,
       count(distinct case when a.customer_id is null then a.order_id end)
         / nullif(count(distinct a.order_id), 0) as part_commandes_anonymes
from achats a
left join premier p on p.customer_id = a.customer_id
group by a.mois
