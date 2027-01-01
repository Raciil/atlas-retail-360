-- Cas T05 à T08, T10, T11 et T14 à T16 : valeurs attendues écrites à la main.
-- Les cas T01 à T04, T09, T12 et T13 sont vérifiés par les autres tests oracle_*.
with actual as (
    select 'T05 stock final' as controle, cast(stock_final as decimal(18,2)) as valeur
    from {{ ref('t05_stock') }}
    union all
    select 'T06 CA', cast(ca_net as decimal(18,2)) from {{ ref('t06_annulation') }}
    union all
    select 'T06 anomalies', cast(nb_cancelled_but_invoiced as decimal(18,2))
    from {{ ref('t06_annulation') }}
    union all
    select 'T07 prix courant', cast(prix_courant as decimal(18,2)) from {{ ref('t07_cdc') }}
    union all
    select 'T07 nombre de lignes', cast(count(*) as decimal(18,2)) from {{ ref('t07_cdc') }}
    union all
    select 'T08 atteinte', cast(atteinte_pct as decimal(18,2)) from {{ ref('t08_budget') }}
    union all
    select 'T10 montant source', cast(montant_source as decimal(18,2))
    from {{ ref('t10_taux_hors_delai') }}
    where statut = 'NON_VALORISE' and ca_eur is null
    union all
    select concat('T11 remise ', line_id), cast(remise_allouee as decimal(18,2))
    from {{ ref('t11_arrondi') }}
    union all
    select 'T14 versions', cast(nb_versions as decimal(18,2))
    from {{ ref('t14_chevauchement') }}
    where statut = 'BLOQUE' and ca_certifie is null
    union all
    select concat('T15 ', scenario), cast(ca_net as decimal(18,2))
    from {{ ref('t15_suppression') }}
    union all
    select 'T16 V1', cast(ca_v1_cloturee as decimal(18,2)) from {{ ref('t16_cloture') }}
    union all
    select 'T16 V2', cast(ca_v2_retraitee as decimal(18,2)) from {{ ref('t16_cloture') }}
),
expected as (
    select * from values
        ('T05 stock final', 12.00),
        ('T06 CA', 0.00),
        ('T06 anomalies', 1.00),
        ('T07 prix courant', 120.00),
        ('T07 nombre de lignes', 1.00),
        ('T08 atteinte', 50.00),
        ('T10 montant source', 100.00),
        ('T11 remise L10', 3.34),
        ('T11 remise L2', 3.33),
        ('T11 remise L9', 3.33),
        ('T14 versions', 2.00),
        ('T15 apres_suppression_v5', 0.00),
        ('T15 final', 130.00),
        ('T16 V1', 200.00),
        ('T16 V2', 180.00)
    as t(controle, valeur)
)
select e.controle, e.valeur as attendu, a.valeur as obtenu
from expected e
left join actual a on a.controle = e.controle
where a.valeur is null or a.valeur != e.valeur
