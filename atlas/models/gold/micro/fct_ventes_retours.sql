{{ config(materialized='table') }}

-- Grain : une ligne par vente facturée (case, order, line) OU par retour (case, return)
select
    'VENTE' as event_type,
    concat(case_id, '|S|', order_id, '|', line_id) as event_key,
    case_id,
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
    cost_eur as cost_eur,
    status,
    reason
from {{ ref('int_sales_lines') }}

union all

select
    'RETOUR' as event_type,
    concat(case_id, '|R|', return_id) as event_key,
    case_id,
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
from {{ ref('int_returns') }}