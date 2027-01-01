{{ config(materialized='table') }}

-- Grain : une ligne par vente facturée (order, line) OU par retour accepté (return)
with events as (

select
    'VENTE' as event_type,
    concat('S|', order_id, '|', line_id) as event_key,
    order_id,
    line_id,
    cast(null as string) as return_id,
    invoice_date as event_date,
    invoice_date as sale_date,
    product_id,
    family_id,
    store_id,
    channel,
    customer_id,
    campaign_id,
    currency,
    qty as qty_event,
    net_sale_eur as ca_eur,
    cost_eur,
    status,
    reason
from {{ ref('int_std_sales_lines') }}

union all

select
    'RETOUR' as event_type,
    concat('R|', return_id) as event_key,
    order_id,
    line_id,
    return_id,
    return_date as event_date,
    sale_date,
    cast(null as string) as product_id,
    family_id,
    store_id,
    channel,
    customer_id,
    campaign_id,
    currency,
    qty_returned as qty_event,
    ca_effect_eur as ca_eur,
    cost_effect_eur as cost_eur,
    status,
    reason
from {{ ref('int_std_returns') }}

)

-- customer_id keeps the source identifier; canonical_customer_id is the merged one.
select
    e.*,
    coalesce(m.canonical_customer_id, e.customer_id) as canonical_customer_id
from events e
left join {{ ref('silver_std_customer_merge') }} m
  on m.source_customer_id = e.customer_id
