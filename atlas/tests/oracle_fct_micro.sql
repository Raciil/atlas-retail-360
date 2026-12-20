-- Oracle écrit à la main : 0 ligne retournée = test réussi
with actual as (
    select
        case_id,
        round(sum(ca_eur), 2) as ca,
        round(sum(cost_eur), 2) as cout,
        round(sum(ca_eur - cost_eur), 2) as marge
    from {{ ref('fct_ventes_retours') }}
    group by case_id
),
expected as (
    select * from values
        ('T01', 207, 140, 67),
        ('T02', 126, 80, 46),
        ('T03', 126, 140, -14),
        ('T04', 105, 63, 42),
        ('T09', 160, 100, 60),
        ('T13', 94, 60, 34)
    as t(case_id, ca, cout, marge)
)
select e.case_id, a.ca, a.cout, a.marge
from expected e
left join actual a on a.case_id = e.case_id
where a.case_id is null
   or a.ca != e.ca
   or a.cout != e.cout
   or a.marge != e.marge