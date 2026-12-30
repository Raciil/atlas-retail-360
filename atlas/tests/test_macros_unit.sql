with actual as (
    select
        {{ to_eur('100', '1.05') }} as chf_100,
        {{ to_eur('60', '1.05') }} as chf_60,
        {{ normalize_text("'  gold '") }} as seg,
        {{ to_eur('cast(null as decimal(18,2))', '1') }} as eur_null
)
select *
from actual
where chf_100 != 105
   or chf_60 != 63
   or seg != 'GOLD'
   or eur_null is not null