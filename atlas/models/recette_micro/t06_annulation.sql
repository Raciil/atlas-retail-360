with lines as (
    select
        case_id, order_id, line_id, product_id, invoice_ts, is_cancelled,
        cast(qty_invoiced as decimal(18,4)) as qty,
        cast(qty_invoiced as decimal(18,4)) * cast(unit_price_ht as decimal(18,4))
            - cast(line_discount_ht as decimal(18,4)) as base
    from {{ source('bronze', 'order_lines') }}
    where case_id = 'T06'
),

eligible as (
    select * from lines
    where invoice_ts is not null
      and lower(is_cancelled) = 'false'
      and qty > 0
),

anomalies as (
    select count(*) as nb
    from lines
    where invoice_ts is not null
      and lower(is_cancelled) = 'true'
      and qty > 0
)

select
    coalesce(sum(e.base), 0) as ca_net,
    coalesce(sum(e.qty * cast(p.unit_cost as decimal(18,4))), 0) as cout,
    (select anomalies.nb from anomalies) as nb_cancelled_but_invoiced
from eligible e
left join {{ source('bronze', 'product_versions') }} p
  on p.product_id = e.product_id and p.case_id = e.case_id