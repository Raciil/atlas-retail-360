select mois, country
from {{ ref('mart_croissance') }}
group by all
having count(*) > 1
