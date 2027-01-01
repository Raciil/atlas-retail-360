{{ config(materialized='table') }}

with typed as (
    select
        case_id,
        return_id,
        try_cast(source_version as int) as source_version,
        order_id,
        line_id,
        return_ts,
        try_cast(substr(return_ts, 1, 10) as date) as return_date,
        try_cast(qty_returned as decimal(18,4)) as qty_returned,
        try_cast(refund_ht as decimal(18,4)) as refund_ht,
        lower(restocked) = 'true' as restocked,
        status,
        updated_at,
        file_name,
        (qty_returned is not null and try_cast(qty_returned as decimal(18,4)) is null)
          or (refund_ht is not null and try_cast(refund_ht as decimal(18,4)) is null)
          or (return_ts is not null and try_cast(substr(return_ts, 1, 10) as date) is null)
          as has_type_error
    from {{ source('bronze', 'returns') }}
),

ranked as (
    select
        *,
        row_number() over (
            partition by case_id, return_id
            order by source_version desc, updated_at desc
        ) as rn
    from typed
)

select
    case_id, return_id, source_version, order_id, line_id, return_ts, return_date,
    qty_returned, refund_ht, restocked, status, updated_at, file_name, has_type_error
from ranked
where rn = 1