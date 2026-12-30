select product_id
from {{ ref('dim_produit') }}
where is_current
group by product_id
having count(*) > 1
