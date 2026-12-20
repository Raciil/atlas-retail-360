select
    r.order_id,
    r.line_id,
    sum(r.qty_returned) as qty_retournee,
    max(l.qty_invoiced) as qty_facturee
from {{ ref('silver_std_returns') }} r
join {{ ref('silver_std_order_lines') }} l
  on l.order_id = r.order_id and l.line_id = r.line_id
where r.status = 'ACCEPTED'
group by r.order_id, r.line_id
having sum(r.qty_returned) > max(l.qty_invoiced)