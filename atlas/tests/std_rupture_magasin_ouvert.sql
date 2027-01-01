-- Un magasin pas encore ouvert, ou déjà fermé, ne peut pas être en rupture.
select f.store_id, f.stock_date, count(*) as nb
from {{ ref('fct_std_stock_journalier') }} f
join {{ ref('dim_magasin') }} m on m.store_id = f.store_id
where f.is_rupture
  and (f.stock_date < m.opening_date or f.stock_date > m.closing_date)
group by f.store_id, f.stock_date
