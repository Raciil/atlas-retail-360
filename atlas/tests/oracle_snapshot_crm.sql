with actual as (
    select segment, dbt_valid_to is null as is_open
    from {{ ref('snap_crm_customers') }}
    where case_id = 'SNAP'
),
expected as (
    select * from values
        ('GOLD', false),
        ('PLATINUM', false),
        ('VIP', true)
    as t(segment, is_open)
)
select e.segment, e.is_open as attendu, a.is_open as obtenu
from expected e
left join actual a on a.segment = e.segment
where a.segment is null or a.is_open != e.is_open
union all
select 'NB_LIGNES', null, null
where (select count(*) from actual) != 3