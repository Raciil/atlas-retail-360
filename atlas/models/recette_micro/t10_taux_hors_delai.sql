with lines as (
    select
        l.case_id, l.order_id,
        o.currency,
        cast(substr(l.invoice_ts, 1, 10) as date) as sale_date,
        cast(l.qty_invoiced as decimal(18,4)) * cast(l.unit_price_ht as decimal(18,4))
            - cast(l.line_discount_ht as decimal(18,4)) as base
    from {{ source('bronze', 'order_lines') }} l
    join {{ source('bronze', 'orders') }} o
      on o.order_id = l.order_id and o.case_id = l.case_id
    where l.case_id = 'T10'
      and l.invoice_ts is not null
      and lower(l.is_cancelled) = 'false'
      and cast(l.qty_invoiced as decimal(18,4)) > 0
),

candidates as (
    select
        l.order_id,
        l.currency,
        l.sale_date,
        l.base,
        cast(f.eur_per_unit as decimal(18,6)) as rate,
        row_number() over (
            partition by l.order_id, l.sale_date
            order by cast(f.rate_date as date) desc
        ) as rn
    from lines l
    left join {{ source('bronze', 'fx_rates') }} f
      on f.case_id = l.case_id
     and f.currency = l.currency
     and cast(f.rate_date as date) <= l.sale_date
     and cast(f.rate_date as date) >= date_sub(l.sale_date, 7)
),

best as (
    select * from candidates where rn = 1
)

select
    currency as devise,
    sum(base) as montant_source,
    max(rate) as taux_utilise,
    case when currency = 'EUR' then sum(base)
         when max(rate) is not null then sum(base * rate) end as ca_eur,
    case when currency = 'EUR' or max(rate) is not null
         then 'VALORISE' else 'NON_VALORISE' end as statut
from best
group by currency