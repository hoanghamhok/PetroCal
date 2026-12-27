select
    product,
    case when product like 'DO %' then 'Diesel' else 'Xăng' end as fuel
from {{ ref('stg_fuel_price') }}
group by product
