-- Le CA du mart de rentabilite = CA du fait
select a.total as mart, b.total as fait
from (select sum(ca_net) as total from {{ ref('mart_rentabilite') }}) a
cross join (select sum(ca_eur) as total from {{ ref('fct_std_ventes_retours') }}) b
where not coalesce(abs(a.total - b.total) <= 0.01, false)
