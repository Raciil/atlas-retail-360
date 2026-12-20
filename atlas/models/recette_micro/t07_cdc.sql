with versions as (
    select
        order_id,
        line_id,
        cast(source_version as int) as source_version,
        cast(unit_price_ht as decimal(18,4)) as unit_price_ht,
        row_number() over (
            partition by order_id, line_id
            order by cast(source_version as int) desc
        ) as rn,
        count(*) over (partition by order_id, line_id) as nb_versions
    from {{ source('bronze', 'order_lines') }}
    where case_id = 'T07'
)

select
    order_id,
    line_id,
    source_version as version_retenue,
    unit_price_ht as prix_courant,
    nb_versions
from versions
where rn = 1