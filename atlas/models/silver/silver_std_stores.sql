{{ config(materialized='table') }}

select
    store_id,
    upper(trim(country)) as country,
    timezone,
    try_cast(opening_date as date) as opening_date,
    try_cast(closing_date as date) as closing_date,
    label
from {{ source('bronze_std', 'stores') }}