{{ config(materialized='table') }}

select event_id, customer_id, segment,
       try_cast(effective_from as timestamp) as effective_from,
       try_cast(recorded_at as timestamp) as recorded_at,
       try_cast(source_version as int) as source_version
from {{ source('bronze_std', 'customer_segment_events') }}
where customer_id is not null
qualify row_number() over (
    partition by event_id
    order by try_cast(source_version as int) desc) = 1
