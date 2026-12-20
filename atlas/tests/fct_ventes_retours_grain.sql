-- Une clé d'événement = une seule ligne
select event_key, count(*) as nb
from {{ ref('fct_ventes_retours') }}
group by event_key
having count(*) > 1