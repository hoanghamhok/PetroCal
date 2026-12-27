with named as (
    select *, concat_ws(' ', brand, model, version, year) as name
    from {{ ref('stg_vehicle') }}
)

select
    *,
    coalesce(combined_rate, urban_rate, extra_rate) is not null as has_rate,
    {{ search_key('brand') }} as brand_key,
    {{ search_key('model') }} as model_key,
    {{ search_key('name') }} as search_key,
    {{ search_words('name') }} as name_words,
    {{ search_words("concat_ws(' ', model, version)") }} as model_words
from named
