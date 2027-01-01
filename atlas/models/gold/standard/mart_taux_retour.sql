{{ config(materialized='table') }}

-- Grain : cohorte (mois de vente) x famille ; retours arretes au 31/08/2026
select
    cast(date_trunc('month', sale_date) as date) as mois_vente,
    family_id,
    sum(case when return_id is null then qty_event else 0 end) as qte_facturee,
    sum(case when return_id is not null then abs(qty_event) else 0 end) as qte_retournee,
    sum(case when return_id is not null then abs(qty_event) else 0 end)
      / nullif(sum(case when return_id is null then qty_event else 0 end), 0) as taux_retour,
    date'2026-08-31' as date_arret
from {{ ref('fct_std_ventes_retours') }}
where event_date <= date'2026-08-31' and ca_eur is not null
group by all
