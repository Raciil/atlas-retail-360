-- Fails on a cycle or chain (a canonical ID that is itself merged), and on two
-- different targets for the same source and version.
select a.source_customer_id
from {{ ref('silver_std_customer_merge') }} a
join {{ ref('silver_std_customer_merge') }} b
  on b.source_customer_id = a.canonical_customer_id

union all

select source_customer_id
from {{ source('bronze_std', 'customer_merge_map') }}
group by source_customer_id, map_version
having count(distinct canonical_customer_id) > 1
