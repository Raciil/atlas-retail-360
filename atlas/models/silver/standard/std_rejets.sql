-- Quarantine table: sales lines, returns and conflicting duplicates, with the reason.
-- full_refresh=false : une reconstruction ne doit pas effacer l'historique des rejets résolus.
{{ config(
    materialized='incremental',
    unique_key='reject_id',
    incremental_strategy='merge',
    full_refresh=false
) }}

with lines as (
    select l.*, to_json(struct(l.*)) as payload
    from {{ source('bronze_std', 'order_lines') }} l
    qualify rank() over (
        partition by order_id, line_id
        order by try_cast(source_version as int) desc
    ) = 1
),

checked as (
    select
        'order_lines' as source_name,
        concat_ws('|', l.order_id, l.line_id) as entity_key,
        l.source_version,
        l.file_name,
        l.payload,
        case
            when l.order_id is null or l.line_id is null then 'CLE_NULLE'
            when o.order_id is null then 'COMMANDE_ABSENTE'
            when o.currency is null or o.currency not in ('EUR', 'CHF', 'TND') then 'DEVISE_INCONNUE'
            when try_cast(l.qty_invoiced as decimal(18,4)) is null
              or try_cast(l.unit_price_ht as decimal(18,4)) is null
              or try_cast(l.line_discount_ht as decimal(18,4)) is null then 'MONTANT_INVALIDE'
            when l.invoice_ts is not null
             and try_cast(l.invoice_ts as timestamp) is null then 'DATE_INVALIDE'
        end as reason
    from lines l
    left join {{ ref('silver_std_orders') }} o
      on o.order_id = l.order_id
),

not_valued as (
    select
        'sales_valuation' as source_name,
        concat_ws('|', order_id, line_id) as entity_key,
        cast(null as string) as source_version,
        cast(null as string) as file_name,
        to_json(struct(*)) as payload,
        reason
    from {{ ref('int_std_sales_lines') }}
    where status = 'NON_VALORISE'
),

rejected_returns as (
    select
        'returns' as source_name,
        return_id as entity_key,
        cast(null as string) as source_version,
        cast(null as string) as file_name,
        to_json(struct(*)) as payload,
        reason
    from {{ ref('int_std_returns') }}
    where status = 'REJETE'
),

-- Two rows with the same key and the same latest version, but different business values.
order_conflicts as (
    select
        'orders' as source_name,
        order_id as entity_key,
        source_version,
        cast(null as string) as file_name,
        to_json(collect_set(business_values)) as payload,
        'DOUBLON_CONFLICTUEL' as reason
    from (
        select order_id, source_version,
               to_json(struct(customer_id, store_id, channel, order_ts, status,
                              currency, campaign_id, order_discount)) as business_values
        from {{ source('bronze_std', 'orders') }}
        where order_id is not null
        qualify rank() over (
            partition by order_id order by try_cast(source_version as int) desc) = 1
    )
    group by order_id, source_version
    having count(distinct business_values) > 1
),

line_conflicts as (
    select
        'order_lines' as source_name,
        concat_ws('|', order_id, line_id) as entity_key,
        source_version,
        cast(null as string) as file_name,
        to_json(collect_set(business_values)) as payload,
        'DOUBLON_CONFLICTUEL' as reason
    from (
        select order_id, line_id, source_version,
               to_json(struct(product_id, qty_ordered, qty_invoiced, unit_price_ht,
                              line_discount_ht, invoice_ts, is_cancelled)) as business_values
        from {{ source('bronze_std', 'order_lines') }}
        where order_id is not null and line_id is not null
        qualify rank() over (
            partition by order_id, line_id
            order by try_cast(source_version as int) desc) = 1
    )
    group by order_id, line_id, source_version
    having count(distinct business_values) > 1
),

current_rejects as (
    select
        sha2(concat_ws('|', source_name, entity_key, source_version, reason), 256) as reject_id,
        *
    from (
        select * from checked where reason is not null
        union all
        select * from not_valued
        union all
        select * from rejected_returns
        union all
        select * from order_conflicts
        union all
        select * from line_conflicts
    )
    qualify row_number() over (partition by reject_id order by payload) = 1
)

select
    c.reject_id, c.source_name, c.entity_key, c.source_version, c.file_name,
    c.payload, c.reason,
    {% if is_incremental() %}
    coalesce(t.detected_at, current_timestamp()) as detected_at,
    {% else %}
    current_timestamp() as detected_at,
    {% endif %}
    'OUVERT' as resolution_status
from current_rejects c
{% if is_incremental() %}
left join {{ this }} t on t.reject_id = c.reject_id

union all

-- A reject that no longer appears has been fixed: keep it, marked as solved.
select
    t.reject_id, t.source_name, t.entity_key, t.source_version, t.file_name,
    t.payload, t.reason, t.detected_at, 'RESOLU' as resolution_status
from {{ this }} t
left anti join current_rejects c on c.reject_id = t.reject_id
{% endif %}