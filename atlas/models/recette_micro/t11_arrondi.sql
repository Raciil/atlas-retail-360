with lines as (
    select
        l.order_id,
        cast(l.line_id as string) as line_id,
        cast(l.qty_invoiced as decimal(18,4)) * cast(l.unit_price_ht as decimal(18,4))
            - cast(l.line_discount_ht as decimal(18,4)) as base,
        cast(o.order_discount as decimal(18,4)) as order_discount
    from {{ source('bronze', 'order_lines') }} l
    join {{ source('bronze', 'orders') }} o
      on o.order_id = l.order_id and o.case_id = l.case_id
    where l.case_id = 'T11'
      and l.invoice_ts is not null
      and lower(l.is_cancelled) = 'false'
      and cast(l.qty_invoiced as decimal(18,4)) > 0
),

rounded as (
    select
        *,
        round(order_discount * base / sum(base) over (partition by order_id), 2) as disc_rounded,
        row_number() over (
            partition by order_id
            order by base desc, line_id asc
        ) as rang
    from lines
),

final as (
    select
        *,
        order_discount - sum(disc_rounded) over (partition by order_id) as reliquat
    from rounded
)

select
    order_id,
    line_id,
    base,
    disc_rounded + case when rang = 1 then reliquat else 0 end as remise_allouee,
    base - (disc_rounded + case when rang = 1 then reliquat else 0 end) as vente_nette
from final
order by line_id