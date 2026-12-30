{{ config(materialized='table') }}

with typed as (
    select
        case_id,
        event_id,
        customer_id,
        upper(trim(segment)) as segment,
        try_cast(effective_from as date) as effective_from,
        try_cast(source_version as int) as source_version,
        try_cast(recorded_at as timestamp) as recorded_at,
        file_name,
        (try_cast(effective_from as date) is null
         or try_cast(source_version as int) is null
         or customer_id is null) as has_type_error
    from {{ source('bronze', 'customer_segment_events') }}
),

ranked as (
    select
        *,
        row_number() over (
            partition by case_id, event_id
            order by source_version desc, recorded_at desc
        ) as rn
    from typed
)

select
    case_id, event_id, customer_id, segment, effective_from,
    source_version, recorded_at, file_name, has_type_error
from ranked
where rn = 1