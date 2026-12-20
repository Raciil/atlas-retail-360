with versions as (
    select
        order_id,
        line_id,
        cast(source_version as int) as sv,
        cast(substr(updated_at, 1, 10) as date) as recorded_date,
        cast(qty_invoiced as decimal(18,4)) * cast(unit_price_ht as decimal(18,4))
            - cast(line_discount_ht as decimal(18,4)) as base
    from {{ source('bronze', 't16_order_lines') }}
    where invoice_ts is not null
      and lower(is_cancelled) = 'false'
      and cast(qty_invoiced as decimal(18,4)) > 0
),

v1 as (
    select *,
        row_number() over (partition by order_id, line_id order by sv desc) as rn
    from versions
    where recorded_date <= date '2026-01-31'
),

v2 as (
    select *,
        row_number() over (partition by order_id, line_id order by sv desc) as rn
    from versions
)

select
    (select sum(base) from v1 where rn = 1) as ca_v1_cloturee,
    (select sum(base) from v2 where rn = 1) as ca_v2_retraitee,
    (select sum(base) from v2 where rn = 1)
      - (select sum(base) from v1 where rn = 1) as ecart