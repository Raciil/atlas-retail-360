{{ config(materialized='table') }}

with typed as (
    select
        case_id,
        product_id,
        cast(effective_from as date) as effective_from,
        cast(effective_to as date) as effective_to,
        family_id,
        label,
        try_cast(unit_cost as decimal(18,4)) as unit_cost,
        cost_currency,
        updated_at,
        file_name
    from {{ source('bronze', 'product_versions') }}
),

dedup as (
    select
        *,
        row_number() over (
            partition by case_id, product_id, effective_from
            order by updated_at desc
        ) as rn
    from typed
),

versions as (
    select * from dedup where rn = 1
)

select
    a.case_id,
    a.product_id,
    a.effective_from,
    a.effective_to,
    a.family_id,
    a.label,
    a.unit_cost,
    a.cost_currency,
    a.updated_at,
    a.file_name,
    count(b.product_id) > 0 as has_overlap
from versions a
left join versions b
  on b.case_id = a.case_id
 and b.product_id = a.product_id
 and b.effective_from <> a.effective_from
 and b.effective_from < coalesce(a.effective_to, date '9999-12-31')
 and a.effective_from < coalesce(b.effective_to, date '9999-12-31')
group by
    a.case_id, a.product_id, a.effective_from, a.effective_to, a.family_id,
    a.label, a.unit_cost, a.cost_currency, a.updated_at, a.file_name