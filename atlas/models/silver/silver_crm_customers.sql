{{ config(materialized='table') }}

with typed as (
    select
        case_id,
        customer_id,
        upper(trim(country)) as country,
        upper(trim(segment)) as segment,
        try_cast(signup_date as date) as signup_date,
        email_synthetic,
        try_cast(updated_at as timestamp) as updated_at,
        file_name,
        (customer_id is null or try_cast(signup_date as date) is null) as has_type_error
    from {{ source('bronze', 'crm_customers') }}
),

ranked as (
    select
        *,
        row_number() over (
            partition by case_id, customer_id
            order by updated_at desc
        ) as rn
    from typed
)

select
    case_id, customer_id, country, segment, signup_date,
    email_synthetic, updated_at, file_name, has_type_error
from ranked
where rn = 1