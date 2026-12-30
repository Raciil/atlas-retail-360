{{ config(
    materialized='incremental',
    unique_key='movement_id',
    incremental_strategy='merge'
) }}

with typed as (
    select
        movement_id,
        try_cast(source_version as int) as source_version,
        product_id,
        store_id,
        try_cast(movement_ts as timestamp) as movement_ts,
        upper(trim(movement_type)) as movement_type,
        try_cast(qty_signed as decimal(18,4)) as qty_signed,
        related_order_id,
        related_return_id,
        try_cast(updated_at as timestamp) as updated_at,
        file_name
    from {{ source('bronze_std', 'stock_movements') }}
),

ranked as (
    select
        *,
        row_number() over (
            partition by movement_id
            order by source_version desc, updated_at desc
        ) as rn
    from typed
)

select
    movement_id, source_version, product_id, store_id, movement_ts,
    movement_type, qty_signed, related_order_id, related_return_id,
    updated_at, file_name
from ranked r
where rn = 1
{% if is_incremental() %}
  and not exists (
      select 1
      from {{ this }} t
      where t.movement_id = r.movement_id
        and t.source_version >= r.source_version
  )
{% endif %}