{{ config(materialized='table') }}

select * from {{ ref('silver_std_calendar') }}