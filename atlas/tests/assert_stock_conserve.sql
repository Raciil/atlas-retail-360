-- Stock au 31/08/2026 = ouverture + mouvements des couples actifs
with gold as (
    select sum(stock_fin_jour) as total
    from {{ ref('fct_std_stock_journalier') }}
    where stock_date = date'2026-08-31'
),
attendu as (
    select (select sum(opening_qty) from {{ ref('silver_std_opening_stock') }})
         + (select sum(m.qty_signed)
            from {{ ref('silver_std_stock_movements') }} m
            join {{ ref('silver_std_opening_stock') }} o
              on o.product_id = m.product_id and o.store_id = m.store_id) as total
)
select gold.total as gold, attendu.total as attendu
from gold cross join attendu
where not coalesce(gold.total = attendu.total, false)
