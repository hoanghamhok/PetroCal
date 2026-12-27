-- Giá vùng 2 không thấp hơn vùng 1, và một kỳ không đổi quá 30%.
select f.*
from {{ ref('fact_fuel_price') }} as f
left join {{ ref('fact_fuel_price') }} as zone1
    on zone1.day = f.day and zone1.product = f.product and zone1.zone = 1
where f.price < zone1.price
    or abs(f.change) > 0.3 * (f.price - f.change)
