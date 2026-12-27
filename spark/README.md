# Xử lý chuyến taxi bằng Spark

Danh mục xe của PetroCal chỉ có 17 nghìn dòng, không cần Spark. Phần này dùng [dữ liệu taxi New York](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page) tháng 8–10/2026: **11,58 triệu chuyến**. Tải ba file `yellow_tripdata_2026-*.parquet` và `taxi_zone_lookup.csv` vào `data/raw/nyc/` trước khi chạy.

```powershell
docker compose --profile spark build
docker compose run --rm --no-deps spark spark/batch.py
```

## Job batch

[batch.py](batch.py) lọc chuyến sai, thêm tên quận rồi ghi Parquet chia theo tháng vào `data/lake/trips`. Còn lại 10,87 triệu chuyến (93,9%). Mỗi điều kiện lọc và lý do nằm ở [trips.py](trips.py), job in số chuyến bị loại theo từng điều kiện.

Chạy lại không sinh dữ liệu trùng, vì mỗi lần chỉ ghi đè đúng các tháng vừa xử lý.

### Đo trước và sau khi tối ưu

Ba tháng, `local[4]`, 3 GB cho driver, ổ HDD. Mỗi cách chạy 2–3 lần.

| Cách làm | Thời gian | Shuffle | Tràn ra đĩa |
|---|---|---|---|
| Sort-merge join | 50,6–60,0 giây | 674 MB | 161–179 MB |
| Broadcast join | 25,0–44,9 giây | 0 | 340 MB |
| Broadcast join, ghi vài file cùng lúc | **15,8–19,4 giây** | **0** | **0** |

- **Broadcast join.** Bảng khu vực chỉ có 265 dòng, nên gửi nó tới mọi task rẻ hơn nhiều so với chia lại 11 triệu chuyến theo khóa. Trong `explain()`, hai bước `Exchange hashpartitioning` ở phía chuyến đi biến mất, còn `SortMergeJoin` thành `BroadcastHashJoin`.
- **Tràn ra đĩa.** Bỏ shuffle rồi vẫn tràn 340 MB. Nguyên nhân là khi ghi chia theo tháng, Spark sắp xếp dữ liệu để mỗi task chỉ mở một file một lúc. `spark.sql.maxConcurrentOutputFileWriters` cho phép mở vài file cùng lúc nên không cần sắp xếp nữa.
- **Dữ liệu lệch.** 87,7% chuyến đón ở Manhattan; khu vực đông nhất có 4,4% số chuyến, trong khi khu vực đứng giữa chỉ có 1.758 chuyến. Khi join bằng shuffle, mọi chuyến cùng khu vực dồn vào một task nên các task nặng nhẹ rất khác nhau. Broadcast join tránh được vì chuyến đi không phải di chuyển.

## Kiểm thử

```powershell
docker compose run --rm --no-deps --entrypoint pytest spark -p no:cacheprovider spark/test_spark.py
```
