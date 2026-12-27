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
