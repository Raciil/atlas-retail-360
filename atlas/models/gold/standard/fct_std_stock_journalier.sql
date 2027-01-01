{{ config(materialized='table') }}

-- Grain : un produit x un magasin x un jour (couples actifs seulement)
-- Stock fin de journée = ouverture + cumul des mouvements jusqu'à la fin du jour local
with pairs as (
    select product_id, store_id, opening_qty
    from {{ ref('silver_std_opening_stock') }}
),

days as (
    select calendar_date as stock_date
    from {{ ref('silver_std_calendar') }}
    where calendar_date between date'2024-09-01' and date'2026-08-31'
),

mouvements as (
    select
        m.product_id,
        m.store_id,
        cast(from_utc_timestamp(m.movement_ts, s.timezone) as date) as mv_date,
        sum(m.qty_signed) as qty_day
    from {{ ref('silver_std_stock_movements') }} m
    join {{ ref('silver_std_stores') }} s on s.store_id = m.store_id
    join pairs p on p.product_id = m.product_id and p.store_id = m.store_id
    group by 1, 2, 3
),

grid as (
    select p.product_id, p.store_id, p.opening_qty, d.stock_date
    from pairs p
    cross join days d
),

joined as (
    select
        g.product_id, g.store_id, g.opening_qty, g.stock_date,
        coalesce(mv.qty_day, 0) as mouvement_jour
    from grid g
    left join mouvements mv
      on mv.product_id = g.product_id
     and mv.store_id = g.store_id
     and mv.mv_date = g.stock_date
)

select
    j.product_id,
    j.store_id,
    j.stock_date,
    j.mouvement_jour,
    j.opening_qty + sum(j.mouvement_jour) over (
        partition by j.product_id, j.store_id
        order by j.stock_date
        rows between unbounded preceding and current row
    ) as stock_fin_jour,
    -- Pas de rupture avant l'ouverture ni après la fermeture du magasin
    (j.opening_qty + sum(j.mouvement_jour) over (
        partition by j.product_id, j.store_id
        order by j.stock_date
        rows between unbounded preceding and current row
    )) <= 0
    and j.stock_date >= s.opening_date
    and (s.closing_date is null or j.stock_date <= s.closing_date) as is_rupture
from joined j
join {{ ref('silver_std_stores') }} s on s.store_id = j.store_id
