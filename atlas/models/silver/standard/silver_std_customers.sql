{{ config(materialized='table') }}

select customer_id, country, segment,
       try_cast(signup_date as date) as signup_date,
       try_cast(updated_at as timestamp) as updated_at
from {{ source('bronze_std', 'crm_customers') }}
where customer_id is not null
qualify row_number() over (
    partition by customer_id
    order by try_cast(updated_at as timestamp) desc) = 1