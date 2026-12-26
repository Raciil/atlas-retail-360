with actual as (
    select
        (select count(*) from {{ ref('fct_std_ventes_retours') }} where event_type = 'VENTE') as nb_ventes,
        (select count(*) from {{ ref('fct_std_ventes_retours') }} where event_type = 'RETOUR') as nb_retours
)
select *
from actual
where nb_ventes != 54023 or nb_retours != 3619