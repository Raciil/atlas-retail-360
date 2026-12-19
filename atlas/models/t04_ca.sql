with lines as (
    select
        l.case_id, l.order_id, l.product_id,
        cast(l.qty_invoiced as decimal(18,4)) as qty,
        cast(l.qty_invoiced as decimal(18,4)) * cast(l.unit_price_ht as decimal(18,4))
            - cast(l.line_discount_ht as decimal(18,4)) as base,
        cast(substr(l.invoice_ts, 1, 10) as date) as sale_date
    from {{ source('bronze', 'order_lines') }} l
    where l.case_id = 'T04'
      and l.invoice_ts is not null
      and lower(l.is_cancelled) = 'false'
      and cast(l.qty_invoiced as decimal(18,4)) > 0
),

valued as (
    select
        l.*,
        o.currency as sale_ccy,
        p.unit_cost,
        p.cost_currency
    from lines l
    join {{ source('bronze', 'orders') }} o
      on o.order_id = l.order_id and o.case_id = l.case_id
    join {{ source('bronze', 'product_versions') }} p
      on p.product_id = l.product_id and p.case_id = l.case_id
),

converted as (
    select
        v.*,
        case when v.sale_ccy = 'EUR' then 1
             else cast(fs.eur_per_unit as decimal(18,6)) end as rate_sale,
        case when v.cost_currency = 'EUR' then 1
             else cast(fc.eur_per_unit as decimal(18,6)) end as rate_cost
    from valued v
    left join {{ source('bronze', 'fx_rates') }} fs
      on fs.case_id = v.case_id
     and fs.currency = v.sale_ccy
     and cast(fs.rate_date as date) = v.sale_date
    left join {{ source('bronze', 'fx_rates') }} fc
      on fc.case_id = v.case_id
     and fc.currency = v.cost_currency
     and cast(fc.rate_date as date) = v.sale_date
)

select
    sum(base * rate_sale) as ca_eur,
    sum(qty * cast(unit_cost as decimal(18,4)) * rate_cost) as cout_eur,
    sum(base * rate_sale) - sum(qty * cast(unit_cost as decimal(18,4)) * rate_cost) as marge_eur
from converted