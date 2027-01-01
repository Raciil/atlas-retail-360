-- Aucune clé perdue ni inventée entre Bronze et Silver, quels que soient les lots chargés.
-- Le nombre attendu vient de Bronze : pas de compteur écrit en dur.
with expected as (
    select 'order_lines' as source_name, count(*) as nb
    from (select distinct order_id, line_id from {{ source('bronze_std', 'order_lines') }})
    union all
    select 'returns', count(*)
    from (select distinct return_id from {{ source('bronze_std', 'returns') }})
    union all
    select 'stock_movements', count(*)
    from (select distinct movement_id from {{ source('bronze_std', 'stock_movements') }})
),
actual as (
    select 'order_lines' as source_name, count(*) as nb from {{ ref('silver_std_order_lines') }}
    union all
    select 'returns', count(*) from {{ ref('silver_std_returns') }}
    union all
    select 'stock_movements', count(*) from {{ ref('silver_std_stock_movements') }}
)
select e.source_name, e.nb as attendu, a.nb as obtenu
from expected e
left join actual a on a.source_name = e.source_name
where a.nb is null or a.nb != e.nb
