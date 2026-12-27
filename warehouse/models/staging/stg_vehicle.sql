select
    id as vehicle_id,
    kind,
    brand,
    model,
    nullif(version, '') as version,
    -- Một số tin đăng cũ ghi năm 0.
    nullif(year, 0) as year,
    fuel,
    cc as engine_cc,
    tank as tank_liters,
    combined as combined_rate,
    urban as urban_rate,
    extra as extra_rate,
    source,
    checked as checked_on
from {{ source('raw', 'vehicle') }}
