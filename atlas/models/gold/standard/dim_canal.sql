{{ config(materialized='table') }}

select distinct channel
from {{ ref('silver_std_orders') }}
where channel is not null