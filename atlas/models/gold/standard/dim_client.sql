{{ config(materialized='table') }}

select customer_id, country, segment as segment_courant, signup_date
from {{ ref('silver_std_customers') }}