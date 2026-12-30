select product_sk, count(*) as nb
from {{ ref('dim_product_hist') }}
group by product_sk
having count(*) > 1