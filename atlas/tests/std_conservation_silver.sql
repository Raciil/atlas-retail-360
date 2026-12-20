with actual as (
    select 'order_lines' as source, count(*) as nb from {{ ref('silver_std_order_lines') }}
    union all
    select 'returns', count(*) from {{ ref('silver_std_returns') }}
    union all
    select 'stock_movements', count(*) from {{ ref('silver_std_stock_movements') }}
),
expected as (
    select * from values
        ('order_lines', 63209),
        ('returns', 4286),
        ('stock_movements', 65338)
    as t(source, nb)
)
select e.source, e.nb as attendu, a.nb as obtenu
from expected e
left join actual a on a.source = e.source
where a.nb is null or a.nb != e.nb