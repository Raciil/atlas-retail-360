-- Alerte (ne bloque pas) : un stock négatif signale un mouvement manquant ou erroné.
{{ config(severity='warn') }}

select product_id, store_id, min(stock_fin_jour) as stock_min
from {{ ref('fct_std_stock_journalier') }}
where stock_fin_jour < 0
group by product_id, store_id
