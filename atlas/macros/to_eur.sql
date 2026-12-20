{% macro to_eur(amount, rate) %}
    round(cast({{ amount }} as decimal(18,6)) * cast({{ rate }} as decimal(18,6)), 2)
{% endmacro %}