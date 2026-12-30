with lines as (
    select
        case_id, order_id, line_id, product_id,
        cast(qty_invoiced as decimal(18,4)) * cast(unit_price_ht as decimal(18,4))
            - cast(line_discount_ht as decimal(18,4)) as base,
        cast(qty_invoiced as decimal(18,4)) as qty
    from {{ source('bronze', 'order_lines') }}
    where case_id = 'T01'
      and invoice_ts is not null
      and lower(is_cancelled) = 'false'
      and cast(qty_invoiced as decimal(18,4)) > 0
),

allocated as (
    select
        l.*,
        round(
            cast(o.order_discount as decimal(18,4)) * l.base
            / sum(l.base) over (partition by l.order_id),
            2
        ) as order_discount_alloc
    from lines l
    join {{ source('bronze', 'orders') }} o
      on o.order_id = l.order_id and o.case_id = l.case_id
),

costed as (
    select
        a.*,
        a.qty * cast(p.unit_cost as decimal(18,4)) as cost
    from allocated a
    join {{ source('bronze', 'product_versions') }} p
      on p.product_id = a.product_id and p.case_id = a.case_id
)

select
    sum(base - order_discount_alloc) as ca_net,
    sum(cost) as cout,
    sum(base - order_discount_alloc) - sum(cost) as marge
from costed