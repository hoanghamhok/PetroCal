{# Bỏ dấu, khoảng trắng và ký tự đặc biệt để tìm "air blade" ra "Air Blade". Giống key() trong api/data.py. #}
{% macro search_key(text) -%}
regexp_replace(normalize(replace(lower({{ text }}), 'đ', 'd'), NFD), '[^a-z0-9]', '', 'g')
{%- endmacro %}
