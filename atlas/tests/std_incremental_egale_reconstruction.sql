-- Un modèle incrémental doit donner le même état qu'une reconstruction complète depuis Bronze,
-- que les lots soient arrivés dans l'ordre, dans le désordre ou rejoués.
with rebuilt as (
    select 'order_lines' as source_name, concat_ws('|', order_id, line_id) as entity_key,
           max(try_cast(source_version as int)) as source_version
    from {{ source('bronze_std', 'order_lines') }}
    where order_id is not null and line_id is not null
    group by order_id, line_id
    union all
    select 'returns', return_id, max(try_cast(source_version as int))
    from {{ source('bronze_std', 'returns') }}
    group by return_id
    union all
    select 'stock_movements', movement_id, max(try_cast(source_version as int))
    from {{ source('bronze_std', 'stock_movements') }}
    group by movement_id
),
incremental as (
    select 'order_lines' as source_name, concat_ws('|', order_id, line_id) as entity_key,
           source_version
    from {{ ref('silver_std_order_lines') }}
    where order_id is not null and line_id is not null
    union all
    select 'returns', return_id, source_version from {{ ref('silver_std_returns') }}
    union all
    select 'stock_movements', movement_id, source_version
    from {{ ref('silver_std_stock_movements') }}
)
select
    coalesce(r.source_name, i.source_name) as source_name,
    coalesce(r.entity_key, i.entity_key) as entity_key,
    r.source_version as version_attendue,
    i.source_version as version_obtenue
from rebuilt r
full outer join incremental i
  on i.source_name = r.source_name and i.entity_key = r.entity_key
where not coalesce(r.source_version = i.source_version, false)
