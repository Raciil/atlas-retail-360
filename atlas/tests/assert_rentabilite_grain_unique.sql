select mois, store_id, channel, family_id
from {{ ref('mart_rentabilite') }}
group by all
having count(*) > 1
