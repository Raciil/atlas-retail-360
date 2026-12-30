with hist as (
    select h.segment, round(sum(s.net_sale_eur), 2) as ca
    from {{ ref('int_sales_lines') }} s
    join {{ ref('dim_customer_segment_hist') }} h
      on h.case_id = s.case_id
     and h.customer_id = s.customer_id
     and s.invoice_date >= h.effective_from
     and (h.effective_to is null or s.invoice_date < h.effective_to)
    where s.case_id = 'T12'
    group by h.segment
),
cur as (
    select c.segment, round(sum(s.net_sale_eur), 2) as ca
    from {{ ref('int_sales_lines') }} s
    join {{ ref('silver_crm_customers') }} c
      on c.case_id = s.case_id and c.customer_id = s.customer_id
    where s.case_id = 'T12'
    group by c.segment
),
actual as (
    select 'HIST' as lecture, segment, ca from hist
    union all
    select 'COURANT' as lecture, segment, ca from cur
),
expected as (
    select * from values
        ('HIST', 'STANDARD', 100),
        ('HIST', 'GOLD', 100),
        ('COURANT', 'GOLD', 200)
    as t(lecture, segment, ca)
)
select e.lecture, e.segment, e.ca as attendu, a.ca as obtenu
from expected e
left join actual a on a.lecture = e.lecture and a.segment = e.segment
where a.ca is null or a.ca != e.ca