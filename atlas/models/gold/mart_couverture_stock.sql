{{ config(materialized='table') }}

-- Grain : produit x magasin x fin de mois
with fins_de_mois as (
    select product_id, store_id, stock_date, stock_fin_jour
    from {{ ref('fct_std_stock_journalier') }}
    where stock_date = last_day(stock_date)
),
ventes as (
    select product_id, store_id, sale_date, sum(qty_event) as qte
    from {{ ref('fct_std_ventes_retours') }}
    where return_id is null and ca_eur is not null
    group by all
)
select s.product_id, s.store_id, s.stock_date, s.stock_fin_jour,
       sum(v.qte) / 28 as sortie_moyenne_28j,
       greatest(s.stock_fin_jour, 0) / nullif(sum(v.qte) / 28, 0) as couverture_jours
from fins_de_mois s
left join ventes v
  on v.product_id = s.product_id and v.store_id = s.store_id
 and v.sale_date between date_sub(s.stock_date, 27) and s.stock_date
group by all
