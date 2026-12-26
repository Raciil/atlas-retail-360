select event_key, count(*) as nb
from {{ ref('fct_std_ventes_retours') }}
group by event_key
having count(*) > 1