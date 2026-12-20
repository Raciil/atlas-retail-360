-- T10 (taux hors délai) et T14 (chevauchement) doivent être NON valorisés, avec la bonne raison.
with expected as (
    select * from values
        ('T10', 'TAUX_MANQUANT'),
        ('T14', 'VERSION_PRODUIT_INVALIDE')
    as t(case_id, raison_attendue)
),

actual as (
    select distinct case_id, reason as raison_obtenue
    from {{ ref('int_sales_lines') }}
    where status = 'NON_VALORISE'
)

select e.case_id, e.raison_attendue, a.raison_obtenue
from expected e
left join actual a on a.case_id = e.case_id
where a.raison_obtenue is null
   or a.raison_obtenue <> e.raison_attendue