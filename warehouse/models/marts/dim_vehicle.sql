select
    *,
    concat_ws(' ', brand, model, version, year) as name,
    coalesce(combined_rate, urban_rate, extra_rate) is not null as has_rate
from {{ ref('stg_vehicle') }}
