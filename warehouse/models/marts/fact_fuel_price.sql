-- Mỗi dòng: giá một sản phẩm, ở một vùng, trong một kỳ điều chỉnh.
select
    day,
    product,
    zone,
    price,
    price - lag(price) over (partition by product, zone order by day) as change,
    lead(day) over (partition by product, zone order by day) as valid_until,
    fetched_at
from {{ ref('stg_fuel_price') }}
