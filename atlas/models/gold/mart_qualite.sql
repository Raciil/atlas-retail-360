{{ config(materialized='table') }}

-- Grain : mois x statut x motif x devise
-- Montant source = base ligne avant remise commande
with lignes as (
    select order_id, line_id,
           qty_invoiced * unit_price_ht - line_discount_ht as montant_source
    from {{ ref('silver_std_order_lines') }}
    qualify row_number() over (
        partition by order_id, line_id order by source_version desc) = 1
)
select cast(date_trunc('month', f.event_date) as date) as mois,
       f.status, f.reason, f.currency,
       count(*) as nb_lignes,
       count_if(f.ca_eur is null) as nb_non_valorise,
       sum(case when f.ca_eur is null and f.return_id is null
                then l.montant_source end) as montant_source_non_valorise
from {{ ref('fct_std_ventes_retours') }} f
left join lignes l on l.order_id = f.order_id and l.line_id = f.line_id
group by all
