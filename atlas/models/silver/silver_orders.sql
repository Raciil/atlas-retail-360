{{ config(materialized='table') }}

with typed as (
    select
        case_id,
        order_id,
        try_cast(source_version as int) as source_version,
        customer_id,
        store_id,
        channel,
        order_ts,
        try_cast(order_ts as timestamp) as order_timestamp,
        status,
        currency,
        campaign_id,
        try_cast(order_discount as decimal(18,4)) as order_discount,
        updated_at,
        file_name,
        (order_discount is not null and try_cast(order_discount as decimal(18,4)) is null)
          or (order_ts is not null and try_cast(order_ts as timestamp) is null)
          as has_type_error
    from {{ source('bronze', 'orders') }}
),

ranked as (
    select
        *,
        row_number() over (
            partition by case_id, order_id
            order by source_version desc, updated_at desc
        ) as rn
    from typed
)

select
    case_id, order_id, source_version, customer_id, store_id, channel,
    order_ts, order_timestamp, status, currency, campaign_id, order_discount,
    updated_at, file_name, has_type_error
from ranked
where rn = 1