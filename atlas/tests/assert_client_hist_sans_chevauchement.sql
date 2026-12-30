select a.customer_id, a.effective_from
from {{ ref('dim_client_hist') }} a
join {{ ref('dim_client_hist') }} b
  on a.customer_id = b.customer_id and a.client_sk <> b.client_sk
 and a.effective_from >= b.effective_from
 and (b.effective_to is null or a.effective_from < b.effective_to)
