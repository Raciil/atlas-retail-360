{{ config(materialized='table') }}

select
    comparable_day,
    try_cast(calendar_date as date) as calendar_date,
    try_cast(month as int) as month,
    try_cast(quarter as int) as quarter,
    try_cast(year as int) as year,
    year_month,
    try_cast(day_of_week as int) as day_of_week,
    try_cast(is_weekend as boolean) as is_weekend
from {{ source('bronze_std', 'calendar') }}
