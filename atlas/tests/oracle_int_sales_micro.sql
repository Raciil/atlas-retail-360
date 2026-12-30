-- Test singulier : retourne des lignes UNIQUEMENT s'il y a un écart (0 ligne = test réussi).
-- Les valeurs attendues sont écrites à la main à partir du sujet (section 18), pas calculées.
with expected as (
    select * from values
        ('T01', 207.00, 140.00, 67.00),
        ('T02', 207.00, 140.00, 67.00),
        ('T03', 207.00, 140.00, 67.00),
        ('T04', 105.00,  63.00, 42.00),
        ('T08', 100.00,  40.00, 60.00),
        ('T09', 160.00, 100.00, 60.00),
        ('T13',  94.00,  60.00, 34.00)
    as t(case_id, ca_attendu, cout_attendu, marge_attendue)
),

actual as (
    select
        case_id,
        sum(net_sale_eur) as ca_obtenu,
        sum(cost_eur) as cout_obtenu,
        sum(net_sale_eur) - sum(cost_eur) as marge_obtenue
    from {{ ref('int_sales_lines') }}
    where status = 'VALORISE'
    group by case_id
)

select
    e.case_id, e.ca_attendu, a.ca_obtenu,
    e.cout_attendu, a.cout_obtenu,
    e.marge_attendue, a.marge_obtenue
from expected e
left join actual a on a.case_id = e.case_id
where a.case_id is null
   or abs(a.ca_obtenu - e.ca_attendu) > 0.01
   or abs(a.cout_obtenu - e.cout_attendu) > 0.01
   or abs(a.marge_obtenue - e.marge_attendue) > 0.01