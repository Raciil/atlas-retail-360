{{ config(materialized='table') }}

-- Grain : mois x campagne x pays
with revenu as (
    select
        date_format(f.event_date, 'yyyy-MM') as mois,
        f.campaign_id,
        s.country,
        sum(coalesce(f.ca_eur, 0)) as revenu_attribue
    from {{ ref('fct_std_ventes_retours') }} f
    left join {{ ref('silver_std_stores') }} s
      on s.store_id = f.store_id
    where f.campaign_id is not null
    group by 1, 2, 3
),

depense_taux as (
    select
        d.campaign_id, d.country, d.spend_date, d.spend, d.currency,
        f.eur_per_unit,
        row_number() over (
            partition by d.campaign_id, d.country, d.spend_date
            order by f.rate_date desc
        ) as rn
    from {{ ref('silver_std_campaign_spend') }} d
    left join {{ ref('silver_std_fx_rates') }} f
      on f.currency = d.currency
     and f.rate_date <= d.spend_date
     and f.rate_date >= date_sub(d.spend_date, 7)
     and not f.has_conflict
),

depense as (
    select
        date_format(spend_date, 'yyyy-MM') as mois,
        campaign_id,
        country,
        sum(case when currency = 'EUR' then spend
                 when eur_per_unit is not null then spend * eur_per_unit end) as depense_eur,
        sum(case when currency <> 'EUR' and eur_per_unit is null then 1 else 0 end) as nb_non_valorise
    from depense_taux
    where rn = 1
    group by 1, 2, 3
)

select
    coalesce(r.mois, d.mois) as mois,
    coalesce(r.campaign_id, d.campaign_id) as campaign_id,
    coalesce(r.country, d.country) as country,
    r.revenu_attribue,
    d.depense_eur,
    d.nb_non_valorise,
    case when d.depense_eur is null or d.depense_eur = 0
         then null else r.revenu_attribue / d.depense_eur end as roas
from revenu r
full outer join depense d
  on d.mois = r.mois and d.campaign_id = r.campaign_id and d.country = r.country