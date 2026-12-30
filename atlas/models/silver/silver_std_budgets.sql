{{ config(materialized='table') }}

with typed as (
    select
        budget_month,
        upper(trim(country)) as country,
        upper(trim(channel)) as channel,
        family_id,
        version,
        try_cast(budget_ca_eur as decimal(18,2)) as budget_ca_eur,
        try_cast(budget_margin_eur as decimal(18,2)) as budget_margin_eur,
        try_cast(approved_at as timestamp) as approved_at
    from {{ source('bronze_std', 'budgets') }}
)

select
    *,
    version = max(version) over (
        partition by budget_month, country, channel, family_id
    ) as is_latest
from typed