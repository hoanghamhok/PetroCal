{# Dùng đúng tên schema đã khai báo (staging, marts), không thêm tiền tố mặc định của dbt. #}
{% macro generate_schema_name(custom_schema_name, node) -%}
    {{ (custom_schema_name or target.schema) | trim }}
{%- endmacro %}
