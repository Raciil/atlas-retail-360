{{ config(materialized='table') }}

select
    md5(concat_ws('|', product_id, cast(effective_from as string))) as product_sk,
    *,
    effective_to is null as is_current
from {{ ref('silver_std_product_versions') }}