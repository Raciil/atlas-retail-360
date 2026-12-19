with lines as (
    select
        l.order_id,
        l.product_id,
        o.channel,
        o.store_id,
        substr(l.invoice_ts, 1, 7) as month,
        cast(l.qty_invoiced as decimal(18,4)) * cast(l.unit_price_ht as decimal(18,4))
            - cast(l.line_discount_ht as decimal(18,4)) as base,
        cast(o.order_discount as decimal(18,4)) as order_discount
    from {{ source('bronze', 'order_lines') }} l
    join {{ source('bronze', 'orders') }} o
      on o.order_id = l.order_id and o.case_id = l.case_id
    where l.case_id = 'T08'
      and l.invoice_ts is not null
      and lower(l.is_cancelled) = 'false'
      and cast(l.qty_invoiced as decimal(18,4)) > 0
),

allocated as (
    select
        *,
        round(order_discount * base / nullif(sum(base) over (partition by order_id), 0), 2) as disc
    from lines
),

sales as (
    select
        a.month,
        case a.store_id when 'S01' then 'FR' end as country,
        a.channel,
        p.family_id,
        sum(a.base - coalesce(a.disc, 0)) as ca_net
    from allocated a
    join {{ source('bronze', 'product_versions') }} p
      on p.product_id = a.product_id and p.case_id = 'T08'
    group by a.month, a.store_id, a.channel, p.family_id
)

select
    s.month,
    s.country,
    s.channel,
    s.family_id,
    s.ca_net,
    cast(b.budget_ca_eur as decimal(18,4)) as budget,
    round(s.ca_net / nullif(cast(b.budget_ca_eur as decimal(18,4)), 0) * 100, 2) as atteinte_pct
from sales s
left join {{ source('bronze', 'budgets') }} b
  on b.case_id = 'T08'
 and b.budget_month = s.month
 and b.country = s.country
 and b.channel = s.channel
 and b.family_id = s.family_id