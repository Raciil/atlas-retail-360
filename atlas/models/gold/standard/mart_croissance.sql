{{ config(materialized='table') }}

-- Grain : mois x pays ; jour N compare a son comparable_day, magasins comparables
with ventes as (
    select store_id, event_date, sum(ca_eur) as ca_net
    from {{ ref('fct_std_ventes_retours') }}
    group by all
),
jours as (
    select calendar_date,
           try_cast(comparable_day as date) as jour_ref,
           cast(date_trunc('month', calendar_date) as date) as mois
    from {{ ref('dim_date') }}
    where calendar_date between date'2024-09-01' and date'2026-08-31'
      and comparable_day is not null
),
periodes as (
    select mois, min(jour_ref) as debut_ref, max(calendar_date) as fin
    from jours
    group by mois
    having count(*) = day(max(calendar_date))
),
magasins as (
    select p.mois, p.debut_ref, m.store_id, m.country
    from periodes p
    join {{ ref('dim_magasin') }} m
      on cast(m.opening_date as date) <= p.debut_ref
     and (m.closing_date is null or cast(m.closing_date as date) >= p.fin)
)
select g.mois, g.country,
       sum(coalesce(c.ca_net, 0)) as ca_n,
       case when g.debut_ref >= date'2024-09-01'
            then sum(coalesce(r.ca_net, 0)) end as ca_n1,
       case when g.debut_ref >= date'2024-09-01' and sum(r.ca_net) > 0
            then sum(coalesce(c.ca_net, 0)) / sum(r.ca_net) - 1 end as croissance
from magasins g
join jours j on j.mois = g.mois
left join ventes c on c.store_id = g.store_id and c.event_date = j.calendar_date
left join ventes r on r.store_id = g.store_id and r.event_date = j.jour_ref
group by g.mois, g.country, g.debut_ref

