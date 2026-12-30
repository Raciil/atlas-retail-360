with lines as (
    select
        l.order_id, l.line_id, l.product_id,
        cast(substr(l.invoice_ts, 1, 10) as date) as sale_date,
        cast(l.qty_invoiced as decimal(18,4)) as qty,
        cast(l.qty_invoiced as decimal(18,4)) * cast(l.unit_price_ht as decimal(18,4))
            - cast(l.line_discount_ht as decimal(18,4)) as base,
        cast(o.order_discount as decimal(18,4)) as order_discount
    from {{ source('bronze', 'order_lines') }} l
    join {{ source('bronze', 'orders') }} o
      on o.order_id = l.order_id and o.case_id = l.case_id
    where l.case_id = 'T13'
      and l.invoice_ts is not null
      and lower(l.is_cancelled) = 'false'
      and cast(l.qty_invoiced as decimal(18,4)) > 0
),

allocated as (
    select *,
        round(order_discount * base / nullif(sum(base) over (partition by order_id), 0), 2) as disc
    from lines
),

costed as (
    select
        a.*,
        cast(p.unit_cost as decimal(18,4)) as unit_cost
    from allocated a
    join {{ source('bronze', 'product_versions') }} p
      on p.case_id = 'T13'
     and p.product_id = a.product_id
     and a.sale_date >= cast(p.effective_from as date)
     and (p.effective_to is null or a.sale_date < cast(p.effective_to as date))
)

select
    sum(base - coalesce(disc, 0)) as ca_net,
    sum(qty * unit_cost) as cout,
    sum(base - coalesce(disc, 0)) - sum(qty * unit_cost) as marge,
    count(*) as nb_lignes_vendues
from costed