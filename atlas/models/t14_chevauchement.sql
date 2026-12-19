with lines as (
    select
        l.order_id, l.line_id, l.product_id,
        cast(substr(l.invoice_ts, 1, 10) as date) as sale_date,
        cast(l.qty_invoiced as decimal(18,4)) * cast(l.unit_price_ht as decimal(18,4))
            - cast(l.line_discount_ht as decimal(18,4)) as base
    from {{ source('bronze', 'order_lines') }} l
    where l.case_id = 'T14'
      and l.invoice_ts is not null
      and lower(l.is_cancelled) = 'false'
      and cast(l.qty_invoiced as decimal(18,4)) > 0
),

matches as (
    select
        l.order_id, l.line_id, l.base,
        count(p.product_id) as nb_versions
    from lines l
    left join {{ source('bronze', 'product_versions') }} p
      on p.case_id = 'T14'
     and p.product_id = l.product_id
     and l.sale_date >= cast(p.effective_from as date)
     and (p.effective_to is null or l.sale_date < cast(p.effective_to as date))
    group by l.order_id, l.line_id, l.base
)

select
    order_id,
    line_id,
    base as montant_source,
    nb_versions,
    case when nb_versions = 1 then 'VALORISE' else 'BLOQUE' end as statut,
    case when nb_versions = 1 then base end as ca_certifie
from matches