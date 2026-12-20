{{ config(materialized='table') }}

with typed as (
    select
        order_id,
        try_cast(source_version as int) as source_version,
        customer_id,
        store_id,
        upper(trim(channel)) as channel,
        try_cast(order_ts as timestamp) as order_ts,
        upper(trim(status)) as status,
        upper(trim(currency)) as currency,
        campaign_id,
        try_cast(order_discount as decimal(18,4)) as order_discount,
        try_cast(updated_at as timestamp) as updated_at,
        file_name
    from {{ source('bronze_std', 'orders') }}
),

ranked as (
    select *,
        row_number() over (
            partition by order_id
            order by source_version desc, updated_at desc
        ) as rn
    from typed
)

select
    order_id, source_version, customer_id, store_id, channel, order_ts,
    status, currency, campaign_id, order_discount, updated_at, file_name
from ranked
where rn = 1