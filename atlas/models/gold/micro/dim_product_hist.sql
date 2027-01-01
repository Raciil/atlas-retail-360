{{ config(materialized='table') }}

-- Grain : une version métier de produit (case, product, effective_from). Intervalle [from, to[
select
    md5(concat_ws('|', case_id, product_id, cast(effective_from as string))) as product_sk,
    case_id,
    product_id,
    family_id,
    label,
    unit_cost,
    cost_currency,
    effective_from,
    effective_to,
    effective_to is null as is_current,
    has_overlap
from {{ ref('silver_product_versions') }}