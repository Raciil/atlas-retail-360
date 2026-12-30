{{ config(materialized='table') }}

-- Grain : une période de validité par (case, client, segment). Intervalle [from, to[
select
    case_id,
    customer_id,
    segment,
    effective_from,
    lead(effective_from) over (
        partition by case_id, customer_id order by effective_from
    ) as effective_to,
    lead(effective_from) over (
        partition by case_id, customer_id order by effective_from
    ) is null as is_current,
    source_version
from {{ ref('silver_customer_segment_events') }}
where has_type_error = false