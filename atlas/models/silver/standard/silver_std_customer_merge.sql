{{ config(materialized='table') }}

-- Current merge map: latest version for each source customer.
select
    source_customer_id,
    canonical_customer_id,
    cast(valid_from as date) as valid_from,
    cast(map_version as int) as map_version,
    cast(recorded_at as timestamp) as recorded_at
from {{ source('bronze_std', 'customer_merge_map') }}
qualify row_number() over (
    partition by source_customer_id
    order by cast(map_version as int) desc, recorded_at desc
) = 1
