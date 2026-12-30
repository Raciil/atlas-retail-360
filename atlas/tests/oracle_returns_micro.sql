with expected as (
    select * from values
        ('T02', -81.00, -60.00),
        ('T03', -81.00,   0.00)
    as t(case_id, ca_attendu, cout_attendu)
),

actual as (
    select
        case_id,
        sum(ca_effect_eur) as ca_obtenu,
        sum(cost_effect_eur) as cout_obtenu
    from {{ ref('int_returns') }}
    where status = 'ACCEPTE'
    group by case_id
)

select e.case_id, e.ca_attendu, a.ca_obtenu, e.cout_attendu, a.cout_obtenu
from expected e
left join actual a on a.case_id = e.case_id
where a.case_id is null
   or abs(a.ca_obtenu - e.ca_attendu) > 0.01
   or abs(a.cout_obtenu - e.cout_attendu) > 0.01