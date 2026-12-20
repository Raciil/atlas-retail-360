{{ config(materialized='table') }}

with typed as (
    select
        case_id,
        budget_month,
        country,
        channel,
        family_id,
        version,
        try_cast(budget_ca_eur as decimal(18,4)) as budget_ca_eur,
        try_cast(budget_margin_eur as decimal(18,4)) as budget_margin_eur,
        approved_at,
        file_name,
        (budget_ca_eur is not null and try_cast(budget_ca_eur as decimal(18,4)) is null)
          or (budget_margin_eur is not null and try_cast(budget_margin_eur as decimal(18,4)) is null)
          as has_type_error,
        row_number() over (
            partition by case_id, budget_month, country, channel, family_id, version
            order by approved_at desc
        ) as rn
    from {{ source('bronze', 'budgets') }}
)

select
    case_id, budget_month, country, channel, family_id, version,
    budget_ca_eur, budget_margin_eur, approved_at, file_name, has_type_error
from typed
where rn = 1