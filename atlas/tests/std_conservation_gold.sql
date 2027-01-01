-- Chaque ligne facturable et chaque retour accepté de Silver se retrouve une fois dans Gold,
-- valorisé ou non. Le nombre attendu vient de Silver : pas de compteur écrit en dur.
with expected as (
    select 'VENTE' as event_type, count(*) as nb
    from {{ ref('silver_std_order_lines') }} l
    join {{ ref('silver_std_orders') }} o on o.order_id = l.order_id
    where l.invoice_ts is not null
      and coalesce(l.op, 'I') <> 'D'
      and not coalesce(l.is_cancelled, false)
      and l.qty_invoiced > 0
      and l.unit_price_ht is not null
      and l.line_discount_ht is not null
      and o.currency is not null
    union all
    select 'RETOUR', count(*)
    from {{ ref('silver_std_returns') }}
    where status = 'ACCEPTED' and qty_returned is not null and refund_ht is not null
),
actual as (
    select event_type, count(*) as nb
    from {{ ref('fct_std_ventes_retours') }}
    group by event_type
)
select e.event_type, e.nb as attendu, a.nb as obtenu
from expected e
left join actual a on a.event_type = e.event_type
where coalesce(a.nb, 0) != e.nb
