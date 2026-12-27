select day, product, zone
from {{ ref('fact_fuel_price') }}
group by day, product, zone
having count(*) > 1
