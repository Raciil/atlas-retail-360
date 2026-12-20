{% macro normalize_text(col) %}
    upper(trim({{ col }}))
{% endmacro %}