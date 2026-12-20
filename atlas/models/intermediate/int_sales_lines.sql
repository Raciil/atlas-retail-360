{{ config(materialized='table') }}

with lines as (
    select
        l.case_id, l.order_id, l.line_id, l.product_id, l.invoice_date,
        l.qty_invoiced as qty,
        l.qty_invoiced * l.unit_price_ht - l.line_discount_ht as base,
        o.store_id, o.channel, o.customer_id, o.campaign_id, o.currency,
        coalesce(o.order_discount, 0) as order_discount
    from {{ ref('silver_order_lines') }} l
    join {{ ref('silver_orders') }} o
      on o.case_id = l.case_id and o.order_id = l.order_id
    where l.invoice_ts is not null
      and not l.is_cancelled
      and l.qty_invoiced > 0
      and not l.has_type_error
      and not o.has_type_error
),

allocated as (
    select
        *,
        case when base > 0 then base else 0 end as pos_base,
        sum(case when base > 0 then base else 0 end)
            over (partition by case_id, order_id) as total_pos_base
    from lines
),

rounded as (
    select
        *,
        round(order_discount * pos_base / nullif(total_pos_base, 0), 2) as disc_rounded,
        row_number() over (
            partition by case_id, order_id
            order by pos_base desc, line_id asc
        ) as rang
    from allocated
),

final_alloc as (
    select
        *,
        order_discount - sum(coalesce(disc_rounded, 0))
            over (partition by case_id, order_id) as reliquat
    from rounded
),

priced as (
    select
        *,
        coalesce(disc_rounded, 0) + case when rang = 1 then reliquat else 0 end as order_discount_alloc,
        order_discount > total_pos_base as has_discount_error
    from final_alloc
),

version_match as (
    select
        p.case_id, p.order_id, p.line_id,
        count(v.product_id) as nb_versions,
        max(v.family_id) as family_id,
        max(v.unit_cost) as unit_cost,
        max(v.cost_currency) as cost_currency
    from priced p
    left join {{ ref('silver_product_versions') }} v
      on v.case_id = p.case_id
     and v.product_id = p.product_id
     and p.invoice_date >= v.effective_from
     and (v.effective_to is null or p.invoice_date < v.effective_to)
    group by p.case_id, p.order_id, p.line_id
),

joined as (
    select p.*, m.nb_versions, m.family_id, m.unit_cost, m.cost_currency
    from priced p
    join version_match m
      on m.case_id = p.case_id and m.order_id = p.order_id and m.line_id = p.line_id
),

needs as (
    select case_id, order_id, line_id, 'sale' as kind, currency as ccy, invoice_date
    from joined
    union all
    select case_id, order_id, line_id, 'cost' as kind, cost_currency as ccy, invoice_date
    from joined
    where cost_currency is not null
),

rate_candidates as (
    select
        n.case_id, n.order_id, n.line_id, n.kind, n.ccy, f.eur_per_unit,
        row_number() over (
            partition by n.case_id, n.order_id, n.line_id, n.kind
            order by f.rate_date desc
        ) as rn
    from needs n
    left join {{ ref('silver_fx_rates') }} f
      on f.case_id = n.case_id
     and f.currency = n.ccy
     and f.rate_date <= n.invoice_date
     and f.rate_date >= date_sub(n.invoice_date, 7)
     and not f.has_conflict
),

rates as (
    select
        case_id, order_id, line_id,
        max(case when kind = 'sale' then (case when ccy = 'EUR' then 1 else eur_per_unit end) end) as rate_sale,
        max(case when kind = 'cost' then (case when ccy = 'EUR' then 1 else eur_per_unit end) end) as rate_cost
    from rate_candidates
    where rn = 1
    group by case_id, order_id, line_id
),

final as (
    select
        j.*, r.rate_sale, r.rate_cost,
        case
            when j.has_discount_error then 'REMISE_IMPOSSIBLE'
            when j.nb_versions <> 1 then 'VERSION_PRODUIT_INVALIDE'
            when r.rate_sale is null
              or (j.cost_currency is not null and r.rate_cost is null) then 'TAUX_MANQUANT'
        end as reason
    from joined j
    left join rates r
      on r.case_id = j.case_id and r.order_id = j.order_id and r.line_id = j.line_id
)

select
    case_id, order_id, line_id, product_id, invoice_date,
    store_id, channel, customer_id, campaign_id, currency,
    qty, base, order_discount_alloc,
    base - order_discount_alloc as net_sale,
    family_id, unit_cost, cost_currency, rate_sale, rate_cost,
    case when reason is null then (base - order_discount_alloc) * rate_sale end as net_sale_eur,
    case when reason is null then qty * unit_cost * rate_cost end as cost_eur,
    case when reason is null then 'VALORISE' else 'NON_VALORISE' end as status,
    reason
from final