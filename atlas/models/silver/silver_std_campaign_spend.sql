{{ config(materialized='table') }}

with typed as (
    select
        campaign_id,
        upper(trim(channel)) as channel,
        upper(trim(country)) as country,
        upper(trim(currency)) as currency,
        try_cast(spend as decimal(18,2)) as spend,
        try_cast(spend_date as date) as spend_date,
        try_cast(updated_at as timestamp) as updated_at
    from {{ source('bronze_std', 'campaign_spend') }}
),

ranked as (
    select *,
        row_number() over (
            partition by campaign_id, spend_date, country
            order by updated_at desc
        ) as rn
    from typed
)

select campaign_id, channel, country, currency, spend, spend_date, updated_at
from ranked
where rn = 1