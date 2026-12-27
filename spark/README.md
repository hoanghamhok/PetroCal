# Xử lý chuyến taxi bằng Spark

Danh mục xe của PetroCal chỉ có 17 nghìn dòng, không cần Spark. Phần này dùng [dữ liệu taxi New York](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page) tháng 8–10/2026: **11,58 triệu chuyến**. Tải ba file `yellow_tripdata_2026-*.parquet` và `taxi_zone_lookup.csv` vào `data/raw/nyc/` trước khi chạy.

```powershell
docker compose --profile spark build
docker compose run --rm --no-deps spark spark/batch.py
```

## Job batch

[batch.py](batch.py) lọc chuyến sai, gộp chuyến bị ghi hai lần, thêm tên quận rồi ghi Parquet chia theo tháng vào `data/lake/trips`. Còn lại 10,80 triệu chuyến (93,3%). Mỗi điều kiện lọc và lý do nằm ở [trips.py](trips.py), job in số chuyến bị loại theo từng điều kiện.

Chạy lại không sinh dữ liệu trùng, vì mỗi lần chỉ ghi đè đúng các tháng vừa xử lý.

### Đo trước và sau khi tối ưu

Ba tháng, `local[4]`, 3 GB cho driver, ổ HDD. Mỗi cách chạy 2–3 lần, chưa có bước gộp chuyến trùng.

| Cách làm | Thời gian | Shuffle | Tràn ra đĩa |
|---|---|---|---|
| Sort-merge join | 50,6–60,0 giây | 674 MB | 161–179 MB |
| Broadcast join | 25,0–44,9 giây | 0 | 340 MB |
| Broadcast join, ghi vài file cùng lúc | **15,8–19,4 giây** | **0** | **0** |

- **Broadcast join.** Bảng khu vực chỉ có 265 dòng, nên gửi nó tới mọi task rẻ hơn nhiều so với chia lại 11 triệu chuyến theo khóa. Trong `explain()`, hai bước `Exchange hashpartitioning` ở phía chuyến đi biến mất, còn `SortMergeJoin` thành `BroadcastHashJoin`.
- **Tràn ra đĩa.** Bỏ shuffle rồi vẫn tràn 340 MB. Nguyên nhân là khi ghi chia theo tháng, Spark sắp xếp dữ liệu để mỗi task chỉ mở một file một lúc. `spark.sql.maxConcurrentOutputFileWriters` cho phép mở vài file cùng lúc nên không cần sắp xếp nữa.
- **Dữ liệu lệch.** 87,7% chuyến đón ở Manhattan; khu vực đông nhất có 4,4% số chuyến, trong khi khu vực đứng giữa chỉ có 1.758 chuyến. Khi join bằng shuffle, mọi chuyến cùng khu vực dồn vào một task nên các task nặng nhẹ rất khác nhau. Broadcast join tránh được vì chuyến đi không phải di chuyển.

### Gộp chuyến trùng

Nguồn ghi lặp khoảng 0,7% số chuyến: hai dòng giống hệt nhau, chỉ khác là bản thứ hai thiếu số khách. Job gộp 71.660 dòng như vậy và giữ bản đủ thông tin.

Muốn gộp thì các dòng giống nhau phải về cùng một task, nên bước này cần shuffle 361 MB và còn làm tràn 264 MB ra đĩa. Cho mỗi task đọc 32 MB thay vì 128 MB thì hết tràn, vì phần dữ liệu của mỗi task đã vừa bộ nhớ.

## Streaming

> Luồng này là **mô phỏng**: [replay.py](replay.py) phát lại 136.716 chuyến của ngày 15/10/2026 như thể chúng đang xảy ra. Giống nguồn thật, 2% sự kiện bị gửi hai lần và 5% đến muộn tới 20 phút.

```text
replay.py ──► thư mục file  ──► stream.py ──► raw.trip_window (PostgreSQL)
          └─► Kafka, 3 partition ─┘   số chuyến và doanh thu mỗi 15 phút, theo khu vực
```

```powershell
docker compose --profile kafka up -d --wait kafka
docker compose run --rm --no-deps spark spark/replay.py --to kafka
docker compose run --rm --no-deps spark spark/stream.py --source kafka --drain
docker compose run --rm --no-deps spark spark/compare.py
```

- **Khóa của chuyến.** Dữ liệu không có mã chuyến, nên khóa là hash của bảy cột nhận dạng. Sự kiện gửi lại có cùng khóa và bị `dropDuplicatesWithinWatermark` loại.
- **Watermark 30 phút.** Sự kiện muộn hơn 30 phút so với sự kiện mới nhất bị bỏ. Đổi lại Spark xóa được trạng thái cũ, bộ nhớ không tăng mãi.
- **Checkpoint** nhớ đã đọc tới đâu. Batch đang làm dở khi job chết sẽ được làm lại.
- **Ghi đè theo khóa** `(cửa sổ, khu vực)` trong một transaction, nên batch làm lại không cộng dồn hai lần.
- **Khóa của Kafka là khu vực đón.** Kafka chỉ giữ thứ tự trong một partition; cùng khu vực thì cùng partition, nên các chuyến của một khu vực đến đúng thứ tự.

### Giết job giữa chừng

[crash_test.sh](crash_test.sh) giết job sau 4 batch, bật lại, rồi so từng ô kết quả với cách tính batch trên cùng ngày:

| Nguồn | Sự kiện đã gửi | Chuyến theo batch | Chuyến theo streaming | Ô khác nhau |
|---|---|---|---|---|
| File | 139.494 | 136.716 | 136.716 | **0** / 8.647 |
| Kafka | 139.494 | 136.716 | 136.716 | **0** / 8.647 |

Hai việc đã sai ở lần chạy đầu và cách sửa:

- Gom theo `window.start` cho kết quả đúng nhưng Spark không xóa trạng thái cũ. Phải gom theo cả cột `window`. Có test kiểm tra trạng thái được dọn.
- Watermark không nhận kiểu thời gian không có múi giờ, nên job đọc giờ New York như UTC. Giá trị giữ nguyên và không bị nhảy khi đổi giờ mùa hè.

**Giới hạn:** một broker Kafka, không có bản sao, và chỉ một ngày dữ liệu.

## Kiểm thử

```powershell
docker compose run --rm --no-deps --entrypoint pytest spark -p no:cacheprovider spark/test_spark.py
```
