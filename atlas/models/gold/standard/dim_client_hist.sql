{{ config(materialized='table') }}

with versions as (
    select *
    from {{ ref('silver_std_segment_events') }}
    where effective_from is not null
    qualify row_number() over (
        partition by customer_id, effective_from
        order by recorded_at desc, source_version desc, event_id desc) = 1
),
periodes as (
    select customer_id, segment, effective_from,
           lead(effective_from) over (
               partition by customer_id order by effective_from) as effective_to
    from versions
)
select md5(concat_ws('|', customer_id, cast(effective_from as string))) as client_sk,
       *,
       effective_to is null as is_current
from periodes