with m as (
    select
        round(sum(budget_ca_eur), 2) as budget_total,
        round(sum(ca_net), 2) as ca_total
    from {{ ref('fct_std_budget_vs_reel') }}
),
src as (
    select
        round((select sum(budget_ca_eur) from {{ ref('silver_std_budgets') }} where is_latest), 2) as budget_total,
        round((select sum(ca_eur) from {{ ref('fct_std_ventes_retours') }}), 2) as ca_total
)
select m.budget_total, src.budget_total as budget_src, m.ca_total, src.ca_total as ca_src
from m cross join src
where m.budget_total != src.budget_total
   or m.ca_total != src.ca_total