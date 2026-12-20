with lines as (
    select
        l.case_id, l.order_id, l.line_id, l.product_id,
        cast(substr(l.invoice_ts, 1, 10) as date) as sale_date,
        cast(l.qty_invoiced as decimal(18,4)) as qty,
        cast(l.qty_invoiced as decimal(18,4)) * cast(l.unit_price_ht as decimal(18,4))
            - cast(l.line_discount_ht as decimal(18,4)) as base
    from {{ source('bronze', 'order_lines') }} l
    where l.case_id = 'T09'
      and l.invoice_ts is not null
      and lower(l.is_cancelled) = 'false'
      and cast(l.qty_invoiced as decimal(18,4)) > 0
),

valued as (
    select
        l.*,
        cast(p.unit_cost as decimal(18,4)) as unit_cost
    from lines l
    join {{ source('bronze', 'product_versions') }} p
      on p.case_id = l.case_id
     and p.product_id = l.product_id
     and l.sale_date >= cast(p.effective_from as date)
     and (p.effective_to is null or l.sale_date < cast(p.effective_to as date))
)

select
    sum(base) as ca_net,
    sum(qty * unit_cost) as cout,
    sum(base) - sum(qty * unit_cost) as marge,
    count(*) as nb_lignes_jointes
from valued