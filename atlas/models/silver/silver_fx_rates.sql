{{ config(materialized='table') }}

with typed as (
    select
        case_id,
        currency,
        try_cast(rate_date as date) as rate_date,
        try_cast(eur_per_unit as decimal(18,6)) as eur_per_unit,
        updated_at,
        file_name
    from {{ source('bronze', 'fx_rates') }}
),

flagged as (
    select
        *,
        min(eur_per_unit) over (partition by case_id, currency, rate_date)
          <> max(eur_per_unit) over (partition by case_id, currency, rate_date) as has_conflict,
        row_number() over (
            partition by case_id, currency, rate_date
            order by updated_at desc
        ) as rn
    from typed
)

select
    case_id, currency, rate_date, eur_per_unit, updated_at, file_name, has_conflict
from flagged
where rn = 1