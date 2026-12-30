select *
from {{ ref('mart_taux_retour') }}
where taux_retour < 0 or taux_retour > 1
