{{ config(materialized='table') }}

with returns as (
    select
        case_id, return_id, order_id, line_id, return_date,
        qty_returned, refund_ht, restocked
    from {{ ref('silver_returns') }}
    where status = 'ACCEPTED'
      and not has_type_error
),

matched as (
    select
        r.case_id, r.return_id, r.order_id, r.line_id, r.return_date,
        r.qty_returned, r.refund_ht, r.restocked,
        s.qty as qty_invoiced,
        s.net_sale,
        s.unit_cost, s.rate_sale, s.rate_cost,
        s.family_id, s.store_id, s.channel, s.customer_id, s.campaign_id, s.currency,
        s.invoice_date as sale_date,
        s.status as sale_status,
        sum(r.qty_returned) over (partition by r.case_id, r.order_id, r.line_id) as qty_returned_total,
        sum(r.refund_ht) over (partition by r.case_id, r.order_id, r.line_id) as refund_total
    from returns r
    left join {{ ref('int_sales_lines') }} s
      on s.case_id = r.case_id and s.order_id = r.order_id and s.line_id = r.line_id
),

checked as (
    select
        *,
        case
            when qty_invoiced is null then 'VENTE_INTROUVABLE'
            when sale_status <> 'VALORISE' then 'VENTE_NON_VALORISEE'
            when qty_returned_total > qty_invoiced or refund_total > net_sale then 'RETOUR_EXCESSIF'
        end as reason
    from matched
)

select
    case_id, return_id, order_id, line_id, return_date, sale_date,
    qty_returned, refund_ht, restocked, currency,
    family_id, store_id, channel, customer_id, campaign_id,
    case when reason is null then -refund_ht * rate_sale end as ca_effect_eur,
    case
        when reason is not null then null
        when restocked then -qty_returned * unit_cost * rate_cost
        else 0
    end as cost_effect_eur,
    case when reason is null then 'ACCEPTE' else 'REJETE' end as status,
    reason
from checked