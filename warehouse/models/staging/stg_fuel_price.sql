-- Một kỳ giá được tải nhiều lần. Giữ lần tải mới nhất của mỗi ngày, sản phẩm và vùng.
with ranked as (
    select
        *,
        row_number() over (
            partition by day, product, zone
            order by fetched_at desc
        ) as rn
    from {{ source('raw', 'fuel_price') }}
)

select day, product, zone, price, fetched_at
from ranked
where rn = 1
