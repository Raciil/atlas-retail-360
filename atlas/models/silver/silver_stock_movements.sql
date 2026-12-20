{{ config(materialized='table') }}

with typed as (
    select
        case_id,
        movement_id,
        try_cast(source_version as int) as source_version,
        product_id,
        store_id,
        movement_ts,
        try_cast(substr(movement_ts, 1, 10) as date) as movement_date,
        movement_type,
        try_cast(qty_signed as decimal(18,4)) as qty_signed,
        updated_at,
        file_name,
        (qty_signed is not null and try_cast(qty_signed as decimal(18,4)) is null)
          or (movement_ts is not null and try_cast(substr(movement_ts, 1, 10) as date) is null)
          as has_type_error
    from {{ source('bronze', 'stock_movements') }}
),

ranked as (
    select
        *,
        row_number() over (
            partition by case_id, movement_id
            order by source_version desc, updated_at desc
        ) as rn
    from typed
)

select
    case_id, movement_id, source_version, product_id, store_id, movement_ts,
    movement_date, movement_type, qty_signed, updated_at, file_name, has_type_error
from ranked
where rn = 1