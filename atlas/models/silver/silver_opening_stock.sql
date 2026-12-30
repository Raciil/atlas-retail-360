{{ config(materialized='table') }}

with typed as (
    select
        case_id,
        product_id,
        store_id,
        try_cast(opening_qty as decimal(18,4)) as opening_qty,
        opening_ts,
        file_name,
        (opening_qty is not null and try_cast(opening_qty as decimal(18,4)) is null) as has_type_error,
        row_number() over (
            partition by case_id, product_id, store_id
            order by opening_ts desc
        ) as rn
    from {{ source('bronze', 'opening_stock') }}
)

select case_id, product_id, store_id, opening_qty, opening_ts, file_name, has_type_error
from typed
where rn = 1