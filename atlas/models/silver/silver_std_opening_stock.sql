{{ config(materialized='table') }}

select
    product_id,
    store_id,
    try_cast(opening_qty as decimal(18,4)) as opening_qty,
    try_cast(opening_ts as timestamp) as opening_ts
from {{ source('bronze_std', 'opening_stock') }}