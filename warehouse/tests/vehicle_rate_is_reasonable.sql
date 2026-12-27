select *
from {{ ref('dim_vehicle') }}
where coalesce(combined_rate, urban_rate, extra_rate) not between 0.5 and 40
    or engine_cc not between 30 and 10000
