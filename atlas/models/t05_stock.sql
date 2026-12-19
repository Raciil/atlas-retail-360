with mov as (
    select
        movement_id,
        product_id,
        store_id,
        qty_signed,
        row_number() over (
            partition by movement_id
            order by cast(source_version as int) desc
        ) as rn
    from {{ source('bronze', 'stock_movements') }}
    where case_id = 'T05'
),

mov_dedup as (
    select movement_id, product_id, store_id, qty_signed
    from mov
    where rn = 1
)

select
    o.product_id,
    o.store_id,
    cast(o.opening_qty as decimal(18,4)) as ouverture,
    coalesce(sum(cast(m.qty_signed as decimal(18,4))), 0) as mouvements,
    cast(o.opening_qty as decimal(18,4))
        + coalesce(sum(cast(m.qty_signed as decimal(18,4))), 0) as stock_final
from {{ source('bronze', 'opening_stock') }} o
left join mov_dedup m
  on m.product_id = o.product_id and m.store_id = o.store_id
where o.case_id = 'T05'
group by o.product_id, o.store_id, o.opening_qty