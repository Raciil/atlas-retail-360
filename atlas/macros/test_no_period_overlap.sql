{% test no_period_overlap(model, key_expr, from_col, to_col) %}

-- Intervalles [from, to[ : 0 ligne retournée = aucun chevauchement
with m as (
    select
        {{ key_expr }} as k,
        {{ from_col }} as f,
        {{ to_col }} as t
    from {{ model }}
)
select a.k, a.f as from_a, a.t as to_a, b.f as from_b
from m a
join m b
  on a.k = b.k
 and a.f < b.f
 and b.f < coalesce(a.t, date'9999-12-31')

{% endtest %}