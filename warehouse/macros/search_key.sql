{# Bỏ dấu, khoảng trắng và ký tự đặc biệt để tìm "air blade" ra "Air Blade". Giống key() trong api/data.py. #}
{% macro search_key(text) -%}
regexp_replace(normalize(replace(lower({{ text }}), 'đ', 'd'), NFD), '[^a-z0-9]', '', 'g')
{%- endmacro %}

{# Bỏ dấu nhưng vẫn cách từng từ, để biết một từ bắt đầu và kết thúc ở đâu: "Škoda Kodiaq 1.4" thành "skoda kodiaq 1 4". #}
{% macro search_words(text) -%}
regexp_replace(
    regexp_replace(normalize(replace(lower({{ text }}), 'đ', 'd'), NFD), '[\u0300-\u036f]', '', 'g'),
    '[^a-z0-9]+', ' ', 'g'
)
{%- endmacro %}
