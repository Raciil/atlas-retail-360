{{ config(
    materialized='incremental',
    unique_key=['order_id', 'line_id'],
    incremental_strategy='merge',
    on_schema_change='append_new_columns'
) }}

with typed as (
    select
        order_id,
        line_id,
        try_cast(source_version as int) as source_version,
        product_id,
        try_cast(qty_ordered as decimal(18,4)) as qty_ordered,
        try_cast(qty_invoiced as decimal(18,4)) as qty_invoiced,
        try_cast(unit_price_ht as decimal(18,4)) as unit_price_ht,
        try_cast(line_discount_ht as decimal(18,4)) as line_discount_ht,
        try_cast(invoice_ts as timestamp) as invoice_ts,
        try_cast(is_cancelled as boolean) as is_cancelled,
        try_cast(updated_at as timestamp) as updated_at,
        file_name,
        upper(trim(op)) as op
    from {{ source('bronze_std', 'order_lines') }}
),

ranked as (
    select
        *,
        row_number() over (
            partition by order_id, line_id
            order by source_version desc, updated_at desc
        ) as rn
    from typed
)

select
    order_id, line_id, source_version, product_id,
    qty_ordered, qty_invoiced, unit_price_ht, line_discount_ht,
    invoice_ts, is_cancelled, updated_at, file_name, op
from ranked r
where rn = 1
{% if is_incremental() %}
  and not exists (
      select 1
      from {{ this }} t
      where t.order_id = r.order_id
        and t.line_id = r.line_id
        and t.source_version >= r.source_version
  )
{% endif %}