{{ config(materialized='table') }}

with typed as (
    select
        case_id,
        order_id,
        line_id,
        try_cast(source_version as int) as source_version,
        product_id,
        try_cast(qty_ordered as decimal(18,4)) as qty_ordered,
        try_cast(qty_invoiced as decimal(18,4)) as qty_invoiced,
        try_cast(unit_price_ht as decimal(18,4)) as unit_price_ht,
        try_cast(line_discount_ht as decimal(18,4)) as line_discount_ht,
        invoice_ts,
        try_cast(substr(invoice_ts, 1, 10) as date) as invoice_date,
        lower(is_cancelled) = 'true' as is_cancelled,
        updated_at,
        file_name,
        -- true ken famma valeur mawjouda ama ma t7awlétch (mathalan "12,5O")
        (qty_invoiced is not null and try_cast(qty_invoiced as decimal(18,4)) is null)
          or (unit_price_ht is not null and try_cast(unit_price_ht as decimal(18,4)) is null)
          or (line_discount_ht is not null and try_cast(line_discount_ht as decimal(18,4)) is null)
          or (invoice_ts is not null and try_cast(substr(invoice_ts, 1, 10) as date) is null)
          as has_type_error
    from {{ source('bronze', 'order_lines') }}
),

ranked as (
    select
        *,
        row_number() over (
            partition by case_id, order_id, line_id
            order by source_version desc, updated_at desc
        ) as rn
    from typed
)

select
    case_id, order_id, line_id, source_version, product_id,
    qty_ordered, qty_invoiced, unit_price_ht, line_discount_ht,
    invoice_ts, invoice_date, is_cancelled, updated_at, file_name,
    has_type_error
from ranked
where rn = 1