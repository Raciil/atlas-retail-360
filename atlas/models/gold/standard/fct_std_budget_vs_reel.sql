{{ config(materialized='table') }}

-- Grain : mois x pays x canal x famille (grain du budget)
with reel as (
    select
        date_format(f.event_date, 'yyyy-MM') as budget_month,
        s.country,
        f.channel,
        f.family_id,
        sum(coalesce(f.ca_eur, 0)) as ca_net,
        sum(coalesce(f.ca_eur, 0) - coalesce(f.cost_eur, 0)) as marge
    from {{ ref('fct_std_ventes_retours') }} f
    left join {{ ref('silver_std_stores') }} s
      on s.store_id = f.store_id
    group by 1, 2, 3, 4
),

budget as (
    select budget_month, country, channel, family_id,
           budget_ca_eur, budget_margin_eur
    from {{ ref('silver_std_budgets') }}
    where is_latest
)

select
    coalesce(r.budget_month, b.budget_month) as budget_month,
    coalesce(r.country, b.country) as country,
    coalesce(r.channel, b.channel) as channel,
    coalesce(r.family_id, b.family_id) as family_id,
    r.ca_net,
    r.marge,
    b.budget_ca_eur,
    b.budget_margin_eur,
    case when b.budget_ca_eur is null or b.budget_ca_eur = 0
         then null else r.ca_net / b.budget_ca_eur end as atteinte_ca
from reel r
full outer join budget b
  on b.budget_month = r.budget_month
 and b.country = r.country
 and b.channel = r.channel
 and b.family_id = r.family_id