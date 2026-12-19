with sales as (
    select
        l.case_id, l.order_id, l.line_id, l.product_id,
        cast(l.qty_invoiced as decimal(18,4)) as qty,
        cast(l.qty_invoiced as decimal(18,4)) * cast(l.unit_price_ht as decimal(18,4))
            - cast(l.line_discount_ht as decimal(18,4)) as base
    from {{ source('bronze', 'order_lines') }} l
    where l.case_id = 'T03'
      and l.invoice_ts is not null
      and lower(l.is_cancelled) = 'false'
      and cast(l.qty_invoiced as decimal(18,4)) > 0
),

allocated as (
    select
        s.*,
        round(
            cast(o.order_discount as decimal(18,4)) * s.base
            / sum(s.base) over (partition by s.order_id),
            2
        ) as disc
    from sales s
    join {{ source('bronze', 'orders') }} o
      on o.order_id = s.order_id and o.case_id = s.case_id
),

costed as (
    select
        a.*,
        cast(p.unit_cost as decimal(18,4)) as unit_cost
    from allocated a
    join {{ source('bronze', 'product_versions') }} p
      on p.product_id = a.product_id and p.case_id = a.case_id
),

ret as (
    select
        r.case_id,
        cast(r.refund_ht as decimal(18,4)) as refund,
        case when lower(r.restocked) = 'true'
             then cast(r.qty_returned as decimal(18,4)) * c.unit_cost
             else 0 end as cost_back
    from {{ source('bronze', 'returns') }} r
    join costed c
      on c.case_id = r.case_id and c.order_id = r.order_id and c.line_id = r.line_id
    where r.case_id = 'T03'
      and r.status = 'ACCEPTED'
),

events as (
    select 'vente' as type, base - disc as ca, qty * unit_cost as cout from costed
    union all
    select 'retour', -refund, -cost_back from ret
)

select type, sum(ca) as ca_net, sum(cout) as cout_net, sum(ca) - sum(cout) as marge
from events
group by type
union all
select 'cumul', sum(ca), sum(cout), sum(ca) - sum(cout)
from events