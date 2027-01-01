{{ config(materialized='table') }}

-- Retours STANDARD : un retour ACCEPTED = une ligne.
-- Effet CA = -refund_ht converti au taux de la vente d'origine.
-- Effet coût = -(qty * coût unitaire) seulement si restocked = true.
-- Un retour qui dépasse la quantité facturée est rejeté (RETOUR_EXCESSIF).

with accepted as (
    select
        return_id, order_id, line_id,
        cast(return_ts as date) as return_date,
        return_ts,
        qty_returned, refund_ht, restocked
    from {{ ref('silver_std_returns') }}
    where status = 'ACCEPTED'
      and qty_returned is not null
      and refund_ht is not null
),

with_sale as (
    select
        r.*,
        s.invoice_date as sale_date,
        s.qty as qty_invoiced,
        s.currency, s.product_id, s.family_id, s.store_id, s.channel,
        s.customer_id, s.campaign_id,
        s.unit_cost, s.rate_sale, s.rate_cost,
        s.status as sale_status,
        s.line_id as sale_line_id
    from accepted r
    left join {{ ref('int_std_sales_lines') }} s
      on s.order_id = r.order_id and s.line_id = r.line_id
),

cumul as (
    select
        *,
        sum(qty_returned) over (
            partition by order_id, line_id
            order by return_ts, return_id
            rows between unbounded preceding and current row
        ) as qty_cumul
    from with_sale
),

flagged as (
    select
        *,
        case
            when sale_line_id is null then 'VENTE_INTROUVABLE'
            when sale_status <> 'VALORISE' then 'VENTE_NON_VALORISEE'
            when qty_cumul > qty_invoiced then 'RETOUR_EXCESSIF'
        end as reason
    from cumul
)

select
    return_id, order_id, line_id, return_date, sale_date,
    qty_returned, refund_ht, restocked, currency, product_id, family_id,
    store_id, channel, customer_id, campaign_id,
    case when reason is null then -(refund_ht * rate_sale) end as ca_effect_eur,
    case when reason is null then
        case when restocked then -(qty_returned * unit_cost * rate_cost) else 0 end
    end as cost_effect_eur,
    case when reason is null then 'ACCEPTE' else 'REJETE' end as status,
    reason
from flagged