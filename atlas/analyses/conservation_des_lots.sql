-- Conservation (sujet, section 13) : chaque enregistrement brut a UN seul devenir par lot.
-- ACCEPTE + REPETITION + OBSOLETE + QUARANTAINE = nombre de lignes du lot.
-- QUARANTAINE ne contient ici que les conflits : même clé, même version, valeurs différentes.
with raw_rows as (
    select
        'order_lines' as source_name,
        file_name,
        concat_ws('|', order_id, line_id) as entity_key,
        try_cast(source_version as int) as source_version,
        to_json(struct(product_id, qty_ordered, qty_invoiced, unit_price_ht,
                       line_discount_ht, invoice_ts, is_cancelled)) as content
    from {{ source('bronze_std', 'order_lines') }}
    union all
    select
        'orders', file_name, order_id, try_cast(source_version as int),
        to_json(struct(customer_id, store_id, channel, order_ts, status,
                       currency, campaign_id, order_discount))
    from {{ source('bronze_std', 'orders') }}
    union all
    select
        'returns', file_name, return_id, try_cast(source_version as int),
        to_json(struct(order_id, line_id, return_ts, qty_returned, refund_ht, restocked, status))
    from {{ source('bronze_std', 'returns') }}
),
ranked as (
    select
        *,
        row_number() over (
            partition by source_name, entity_key, source_version, content order by file_name
        ) as occurrence,
        max(source_version) over (partition by source_name, entity_key) as last_version,
        min(content) over (partition by source_name, entity_key, source_version) as min_content,
        max(content) over (partition by source_name, entity_key, source_version) as max_content
    from raw_rows
)
select
    source_name,
    file_name,
    count(*) as lignes_du_lot,
    sum(case when occurrence = 1 and min_content = max_content
                  and source_version = last_version then 1 else 0 end) as accepte,
    sum(case when occurrence > 1 then 1 else 0 end) as repetition,
    sum(case when occurrence = 1 and min_content = max_content
                  and source_version < last_version then 1 else 0 end) as obsolete,
    sum(case when occurrence = 1 and min_content <> max_content then 1 else 0 end) as quarantaine
from ranked
group by source_name, file_name
order by source_name, file_name
