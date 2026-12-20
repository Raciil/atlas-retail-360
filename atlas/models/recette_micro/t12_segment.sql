with events as (
    select
        customer_id,
        segment,
        cast(effective_from as date) as effective_from,
        lead(cast(effective_from as date)) over (
            partition by customer_id
            order by cast(effective_from as date)
        ) as effective_to
    from {{ source('bronze', 'customer_segment_events') }}
    where case_id = 'T12'
),

sales as (
    select
        o.customer_id,
        cast(substr(l.invoice_ts, 1, 10) as date) as sale_date,
        cast(l.qty_invoiced as decimal(18,4)) * cast(l.unit_price_ht as decimal(18,4))
            - cast(l.line_discount_ht as decimal(18,4)) as base
    from {{ source('bronze', 'order_lines') }} l
    join {{ source('bronze', 'orders') }} o
      on o.order_id = l.order_id and o.case_id = l.case_id
    where l.case_id = 'T12'
      and l.invoice_ts is not null
      and lower(l.is_cancelled) = 'false'
      and cast(l.qty_invoiced as decimal(18,4)) > 0
),

historique as (
    select
        'historique' as lecture,
        e.segment,
        sum(s.base) as ca_net,
        count(*) as nb_lignes
    from sales s
    join events e
      on e.customer_id = s.customer_id
     and s.sale_date >= e.effective_from
     and (e.effective_to is null or s.sale_date < e.effective_to)
    group by e.segment
),

courant as (
    select
        'courant' as lecture,
        c.segment,
        sum(s.base) as ca_net,
        count(*) as nb_lignes
    from sales s
    join {{ source('bronze', 'crm_customers') }} c
      on c.customer_id = s.customer_id and c.case_id = 'T12'
    group by c.segment
)

select * from historique
union all
select * from courant
order by lecture, segment