-- Hai vùng giá của Petrolimex. Tỉnh "mixed" có cả địa bàn vùng 1 lẫn vùng 2.
select
    z.zone,
    'Vùng ' || z.zone as name,
    array_agg(p.province order by p.province) as provinces
from (values (1), (2)) as z (zone)
join {{ ref('province_zone') }} as p
    on p.zone = z.zone::text or p.zone = 'mixed'
group by z.zone
