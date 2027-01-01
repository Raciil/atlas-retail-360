{{ config(materialized='table') }}

with typed as (
    select
        upper(trim(currency)) as currency,
        try_cast(rate_date as date) as rate_date,
        try_cast(eur_per_unit as decimal(18,6)) as eur_per_unit,
        try_cast(updated_at as timestamp) as updated_at,
        file_name
    from {{ source('bronze_std', 'fx_rates') }}
)

select
    currency,
    rate_date,
    max(eur_per_unit) as eur_per_unit,
    count(distinct eur_per_unit) > 1 as has_conflict,
    max(updated_at) as updated_at
from typed
group by currency, rate_date