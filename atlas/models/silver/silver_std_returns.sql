{{ config(
    materialized='incremental',
    unique_key='return_id',
    incremental_strategy='merge'
) }}

with typed as (
    select
        return_id,
        try_cast(source_version as int) as source_version,
        order_id,
        line_id,
        try_cast(return_ts as timestamp) as return_ts,
        try_cast(qty_returned as decimal(18,4)) as qty_returned,
        try_cast(refund_ht as decimal(18,4)) as refund_ht,
        try_cast(restocked as boolean) as restocked,
        upper(trim(status)) as status,
        try_cast(updated_at as timestamp) as updated_at,
        file_name
    from {{ source('bronze_std', 'returns') }}
),

ranked as (
    select
        *,
        row_number() over (
            partition by return_id
            order by source_version desc, updated_at desc
        ) as rn
    from typed
)

select
    return_id, source_version, order_id, line_id, return_ts,
    qty_returned, refund_ht, restocked, status, updated_at, file_name
from ranked r
where rn = 1
{% if is_incremental() %}
  and not exists (
      select 1
      from {{ this }} t
      where t.return_id = r.return_id
        and t.source_version >= r.source_version
  )
{% endif %}