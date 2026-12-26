select *
from {{ ref('mart_rentabilite') }}
where ca_net <= 0 and taux_marge is not null
