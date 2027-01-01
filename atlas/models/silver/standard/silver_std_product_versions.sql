{{ config(materialized='table') }}

with typed as (
    select
        product_id,
        try_cast(effective_from as date) as effective_from,
        try_cast(effective_to as date) as effective_to,
        family_id,
        label,
        try_cast(unit_cost as decimal(18,4)) as unit_cost,
        upper(trim(cost_currency)) as cost_currency,
        try_cast(updated_at as timestamp) as updated_at,
        file_name
    from {{ source('bronze_std', 'product_versions') }}
),

ranked as (
    select *,
        row_number() over (
            partition by product_id, effective_from
            order by updated_at desc
        ) as rn
    from typed
),

dedup as (
    select * from ranked where rn = 1
)

select
    product_id, effective_from, effective_to, family_id, label,
    unit_cost, cost_currency, updated_at, file_name,
    (
        lag(effective_from) over (partition by product_id order by effective_from) is not null
        and (
            lag(effective_to) over (partition by product_id order by effective_from) is null
            or lag(effective_to) over (partition by product_id order by effective_from) > effective_from
        )
    ) as has_overlap
from dedup