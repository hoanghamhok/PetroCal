# Kho dữ liệu

PostgreSQL 18 có pgvector, chạy trong Docker ở cổng 55433, tách khỏi database của ứng dụng. dbt biến dữ liệu gốc thành bảng phân tích:

```text
raw       dữ liệu gốc, chỉ thêm vào          pipelines/
  ↓ dbt
staging   làm sạch, giữ giá mới nhất         models/staging/
  ↓ dbt
marts     fact và dimension cho ứng dụng     models/marts/
```

| Bảng | Mỗi dòng là |
|---|---|
| `fact_fuel_price` | Giá một sản phẩm, ở một vùng, trong một kỳ điều chỉnh. Có mức thay đổi so với kỳ trước |
| `dim_product` | Một loại xăng hoặc dầu |
| `dim_region` | Một vùng giá và các tỉnh thuộc vùng đó |
| `dim_vehicle` | Một mẫu xe |

## Chạy

Trong PowerShell, từ thư mục gốc. dbt đọc mật khẩu từ biến môi trường, không tự đọc `.env`:

```powershell
$env:DBT_RUNNER_PASSWORD = (Select-String -Path .env -Pattern '^DBT_RUNNER_PASSWORD=(.*)').Matches[0].Groups[1].Value
.\.venv\Scripts\dbt.exe build --project-dir warehouse --profiles-dir warehouse
```

Hoặc để Airflow chạy mỗi ngày lúc 16 giờ:

```powershell
docker compose --profile airflow up -d --build --wait
```

Mở [Airflow](http://localhost:8080) rồi bật DAG `fuel_prices`. `fuel_prices_backfill` đọc lại mọi HTML đã lưu, dùng sau khi sửa parser.

## Kiểm tra dữ liệu

`dbt build` dừng khi một kiểm tra không đạt, nên bảng phía sau không được dựng từ dữ liệu sai:

- khóa không trùng và không trống, giá trị nằm trong danh sách cho phép, mọi sản phẩm và vùng trong fact đều có ở dimension;
- giá vùng 2 không thấp hơn vùng 1, và một kỳ không đổi quá 30%;
- mức tiêu hao từ 0,5 đến 40 lít/100 km.

## Quyền truy cập

| Role | Được làm |
|---|---|
| `raw_writer` | Ghi vào `raw` và `rag` |
| `dbt_runner` | Đọc `raw`, ghi `staging` và `marts` |
| `mart_reader` | Chỉ đọc `marts` và `rag`. API dùng role này |

Quyền được tạo trong [init](init) khi khởi tạo database, và có test kiểm tra từng role không làm được việc của role khác.

## Index có tác dụng đến đâu

[tuning.py](tuning.py) nạp 4,1 triệu chuyến taxi của tháng 10/2026 rồi đo bằng `EXPLAIN (ANALYZE, BUFFERS)`, mỗi câu 5 lần, lấy trung vị:

| Truy vấn | Trước | Sau khi thêm index | Trang 8 KB phải đọc |
|---|---|---|---|
| Một khu vực trong một ngày | 67 ms | **1 ms** | 34.032 → 1.041 |
| Thời gian trung vị của một tuyến | 93 ms | **5 ms**, chỉ đọc index | 33.266 → 114 |
| `date(pickup_at) = '2026-10-15'` | 83 ms | 85 ms, **không dùng index** | 33.991 → 33.991 |
| Cùng điều kiện, viết thành khoảng thời gian | | **7 ms**, chỉ đọc index | 285 trang của index |
| `passengers = 1` | 131 ms | 138 ms, **không dùng index** | 33.991 → 33.991 |

Hai trường hợp PostgreSQL bỏ qua index:

- **Cột nằm trong hàm.** Index lưu `pickup_at`, không lưu `date(pickup_at)`. Viết lại thành khoảng `>=` và `<` thì dùng được.
- **Điều kiện lấy phần lớn bảng.** Đọc cả bảng theo thứ tự rẻ hơn nhảy qua lại giữa index và bảng.

Đổi lại, mỗi index làm ghi chậm hơn và chiếm thêm đĩa, nên các index này chỉ tạo khi chạy phép đo.
