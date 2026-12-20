with versions as (
    select
        order_id,
        line_id,
        cast(source_version as int) as sv,
        op,
        invoice_ts,
        is_cancelled,
        cast(qty_invoiced as decimal(18,4)) as qty,
        cast(qty_invoiced as decimal(18,4)) * cast(unit_price_ht as decimal(18,4))
            - cast(line_discount_ht as decimal(18,4)) as base
    from {{ source('bronze', 't15_order_lines') }}
),

scenarios as (
    select 'apres_suppression_v5' as scenario, 5 as max_v
    union all
    select 'final', 999
),

ranked as (
    select
        s.scenario,
        v.*,
        row_number() over (
            partition by s.scenario, v.order_id, v.line_id
            order by v.sv desc
        ) as rn
    from scenarios s
    join versions v on v.sv <= s.max_v
)

select
    scenario,
    max(sv) as version_retenue,
    max(op) as op_retenue,
    sum(case when op <> 'D'
              and invoice_ts is not null
              and lower(is_cancelled) = 'false'
              and qty > 0
             then base else 0 end) as ca_net
from ranked
where rn = 1
group by scenario