{{ config(materialized='table') }}

select campaign_id from {{ ref('silver_std_orders') }}
where campaign_id is not null
union
select campaign_id from {{ ref('silver_std_campaign_spend') }}
where campaign_id is not null