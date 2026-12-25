# Lộ trình 7 tuần: PetroCal cho Data Engineer và AI Engineer

Mục tiêu là mở rộng PetroCal từ ứng dụng tính tiền xăng thành **nền tảng dữ liệu và AI về chi phí đi xe**, đủ để nộp các vị trí fresher–junior Data Engineer, Generative AI và ML Engineer.

- **Thời gian:** 7 tuần, khoảng 30–35 giờ/tuần.
- **Ngoài phạm vi 7 tuần:** Computer Vision, Kubernetes chuyên sâu, fine-tune LLM. Có bài học riêng ở phần Mở rộng của trang học; Computer Vision sẽ làm thành project riêng.
- **Trạng thái:** đây là kế hoạch. Các lệnh và đoạn mã bên dưới chưa được chạy thử trong repo.

## Mục lục

1. [Phạm vi](#1-phạm-vi)
2. [Lộ trình tổng quan](#2-lộ-trình-tổng-quan)
3. [Chuẩn bị](#3-chuẩn-bị)
4. [Hướng dẫn từng tuần](#4-hướng-dẫn-từng-tuần)
5. [Đối chiếu với JD](#5-đối-chiếu-với-jd)
6. [Cách học để phỏng vấn](#6-cách-học-để-phỏng-vấn)
7. [Khi bị chậm](#7-khi-bị-chậm)
8. [Lưu ý khi công khai project](#8-lưu-ý-khi-công-khai-project)

## 1. Phạm vi

| Module | Nội dung |
|---|---|
| **Data pipeline** | Thu thập, làm sạch và lưu giá xăng, dữ liệu xe |
| **Big data** | Xử lý NYC Taxi bằng Spark (theo lô và luồng mô phỏng), đưa lên AWS |
| **Trợ lý AI** | Hỏi đáp về xe, giá xăng, chi phí và tài liệu đăng kiểm |
| **ML** | Dự đoán thời gian chuyến đi, có API và giám sát |

Ứng dụng Next.js hiện tại giữ vai trò giao diện.

```text
Giá xăng, PDF đăng kiểm, danh mục xe          NYC Taxi
        ↓  Python + Airflow                       ↓  PySpark
Dữ liệu gốc (file/S3)                    Parquet (file/S3)
        ↓  dbt + data test                        │
PostgreSQL: staging → marts                       │
        │                                         ↓
        └─→ RAG (pgvector) + LLM gọi tool    Mô hình ML + MLflow
                          ↓                       ↓
                          └──────→ FastAPI ←──────┘
                                      ↓
                               Next.js hiện có
```

Dữ liệu xe của PetroCal chỉ có khoảng 17 nghìn dòng, không cần đến Spark. NYC Taxi được dùng để có khối lượng đủ lớn cho Spark và mô hình ML.

## 2. Lộ trình tổng quan

| Tuần | Việc cần làm | Kiến thức trong JD | Xong khi | Có thể nộp |
|---|---|---|---|---|
| **1** | Crawler giá xăng, lưu HTML gốc, làm sạch, nạp PostgreSQL | Git, Python, pandas, bash, SQL, ETL | Chạy hai lần không trùng dữ liệu, có test | |
| **2** | dbt staging và marts, Airflow DAG có retry | ELT, data warehouse, Airflow, chất lượng dữ liệu | DAG tự chạy, dữ liệu sai thì báo lỗi | |
| **3** | PySpark, tối ưu index, phân quyền, CI | Spark batch, data lake, tối ưu SQL, governance | Có số đo trước và sau tối ưu | Data Engineer cơ bản |
| **4** | Streaming từ file (2 ngày), Kafka (1 ngày), AWS (3 ngày) | Structured Streaming, Kafka, S3, IAM, Athena, Glue | Tắt job rồi bật lại không mất hay trùng dữ liệu | Data Engineer có Spark |
| **5** | FastAPI, tool calling, RAG | LLM, prompt, embedding, vector database | Trả lời đúng chi phí, có trích nguồn | |
| **6** | LangGraph, đánh giá, deploy | LangChain, LangGraph, Docker | Có link demo và điểm đánh giá | Generative AI |
| **7** | XGBoost, MLflow, API, kiểm tra drift | Feature engineering, tuning, serving, MLOps | Thắng baseline trên dữ liệu tháng sau | ML Engineer |

Nếu chỉ có 6 tuần, nộp đơn sau tuần 6 và làm tuần 7 trong lúc chờ phỏng vấn.

### Lịch mỗi tuần

| Ngày | Việc |
|---|---|
| Thứ 2 | Học khái niệm và làm ví dụ nhỏ |
| Thứ 3–5 | Xây phần chính |
| Thứ 6 | Cố tình gây lỗi, sửa và đo kết quả |
| Thứ 7 | Viết README, phỏng vấn thử |
| Chủ nhật | Nghỉ hoặc làm bù |

Mỗi ngày luyện thêm 30–45 phút SQL hoặc Python.

## 3. Chuẩn bị

Tạo các thư mục:

```text
pipelines/   crawler, parser, nạp dữ liệu
warehouse/   dbt
dags/        Airflow
spark/       batch và streaming
api/         FastAPI
assistant/   tool calling, RAG, đánh giá
ml/          huấn luyện và giám sát
```

Thêm `.venv/` và `data/` vào `.gitignore`, rồi tạo môi trường Python:

```powershell
python -m venv .venv
```

```powershell
.\.venv\Scripts\python.exe -m pip install requests beautifulsoup4 pandas "psycopg[binary]" pytest
```

Thêm một service PostgreSQL riêng vào `compose.yaml` bằng image `pgvector/pgvector:pg18`. Cách này tách kho dữ liệu khỏi database của ứng dụng và có sẵn pgvector cho tuần 5.

## 4. Hướng dẫn từng tuần

### Tuần 1: Crawler và nạp dữ liệu

| Ngày | Việc |
|---|---|
| 1 | Commit phần code đang dở; đọc `parsePrices` trong [lib/sync.ts](../lib/sync.ts) |
| 2 | Viết `fetch.py`: tải trang WebGia, có timeout, lưu nguyên HTML vào `data/raw/webgia/<ngày>/<giờ>.html` |
| 3 | Viết `parse.py` và 5 test: đúng, giá sai, thiếu bảng, ngày tương lai, dòng trùng |
| 4 | Tạo bảng, nạp dữ liệu, chạy lại hai lần để kiểm tra trùng |
| 5 | Nạp các file JSON xe bằng pandas; viết script bash chạy toàn bộ |
| 6 | Tự giải thích idempotent, primary key, transaction và lý do lưu dữ liệu gốc |

```sql
CREATE SCHEMA raw;
CREATE TABLE raw.fuel_price (
  snapshot_id text,
  product     text,
  zone        smallint,
  day         date NOT NULL,
  price       int NOT NULL,
  fetched_at  timestamptz NOT NULL,
  PRIMARY KEY (snapshot_id, product, zone)
);
```

Dùng đường dẫn file làm `snapshot_id` và nạp bằng `ON CONFLICT DO NOTHING`, nên nạp lại cùng một file không sinh dòng trùng. Bảng giá của ứng dụng hiện ghi đè khi lấy lại trong cùng ngày; bảng này giữ đủ lịch sử.

**Phải trả lời được**

- Idempotent là gì và pipeline này đạt được bằng cách nào?
- Vì sao lưu HTML gốc thay vì chỉ lưu kết quả?
- Transaction giúp gì khi nạp dữ liệu bị lỗi giữa chừng?

### Tuần 2: dbt và Airflow

1. **Staging:** giữ bản mới nhất của mỗi giá. PostgreSQL không cho dùng window function trong `WHERE`, nên đặt trong CTE rồi lọc ở ngoài.

   ```sql
   WITH ranked AS (
     SELECT *,
            ROW_NUMBER() OVER (
              PARTITION BY day, product, zone
              ORDER BY fetched_at DESC
            ) AS rn
     FROM raw.fuel_price
   )
   SELECT day, product, zone, price, fetched_at
   FROM ranked
   WHERE rn = 1;
   ```

2. **Marts:** tạo `fact_fuel_price`, `dim_vehicle`, `dim_region`.
3. **Data test:** `unique`, `not_null`, `relationships`, `accepted_values`.
4. **Airflow:** chạy bằng Docker, tạo DAG `fetch → load → dbt build`, có retry và cảnh báo.
5. **Chạy lại dữ liệu cũ:** crawler chỉ lấy bảng giá đang hiển thị, nên backfill nghĩa là parse lại các file HTML đã lưu.
6. Cố tình làm hỏng một bước để tập đọc log và chạy lại.

**Phải trả lời được**

- ETL khác ELT thế nào?
- Fact và dimension khác nhau ra sao?
- Retry có thể gây hại khi nào?
- Backfill là gì?

### Tuần 3: Spark, tối ưu SQL và CI

1. Chạy PySpark trong Docker để tránh lỗi cài đặt trên Windows. Bắt đầu với 1 tháng NYC Taxi, sau đó tăng lên 3 tháng.
2. Lọc chuyến sai, join bảng khu vực bằng `broadcast`, ghi Parquet chia theo tháng.
3. Xem `explain()` và Spark UI; ghi lại số dòng, thời gian chạy và lượng shuffle.
4. Nạp một phần dữ liệu vào PostgreSQL, so sánh `EXPLAIN (ANALYZE, BUFFERS)` trước và sau khi thêm index.
5. Tạo ba role: ghi raw, chạy dbt, chỉ đọc marts. Để mật khẩu trong `.env`.
6. GitHub Actions chạy lint, pytest và `dbt build`.

**Phải trả lời được**

- Shuffle và data skew là gì, xử lý thế nào?
- Khi nào dùng broadcast join?
- Khi nào PostgreSQL không dùng index?
- Vì sao dùng Parquet thay cho CSV?

### Tuần 4: Streaming, Kafka và AWS

**Ngày 1–2: Structured Streaming từ file**

1. Viết script chia chuyến đi thành nhiều file nhỏ và thả dần vào một thư mục. Đây là luồng **mô phỏng**, cần ghi rõ trong CV.
2. Dữ liệu không có mã chuyến, nên tạo khóa bằng hash của các cột chính.
3. Đọc bằng `readStream`, thêm watermark, loại trùng, tổng hợp theo cửa sổ 15 phút và lưu checkpoint.
4. Tắt job giữa chừng rồi bật lại, kiểm tra có mất hoặc trùng dữ liệu không.

**Ngày 3: Kafka**

1. Chạy một broker Kafka bằng Docker, tạo topic có 3 partition.
2. Viết producer gửi chuyến đi vào topic; giải thích vì sao chọn khóa đó.
3. Đổi nguồn của job streaming từ thư mục file sang Kafka. Tắt giữa chừng, bật lại, so tổng với kết quả batch.

**Ngày 4–6: AWS** (ngày 4: S3 và IAM, ngày 5: Athena, ngày 6: Glue)

1. Đặt cảnh báo ngân sách, bật MFA, không dùng tài khoản root hằng ngày.
2. Tạo S3 bucket chặn truy cập công khai; chỉ cấp quyền IAM trên bucket đó.
3. Tạo bảng Athena có partition, so sánh lượng dữ liệu quét khi có và không lọc partition.
4. Đưa job PySpark tuần 3 lên Glue, rồi xóa tài nguyên không dùng.
5. MWAA chỉ cần hiểu ở mức khái niệm: Airflow do AWS quản lý.

**Phải trả lời được**

- Watermark và checkpoint khác nhau thế nào?
- Dữ liệu đến muộn hơn watermark thì sao?
- Data lake khác data warehouse ra sao?
- Kafka đảm bảo thứ tự ở mức nào, consumer group và offset dùng để làm gì?
- IAM role khác IAM user thế nào?

### Tuần 5: Tool calling và RAG

**Tool calling**

1. Viết ba API bằng FastAPI: tìm xe, lấy giá, tính chi phí.
2. Tự viết vòng lặp: LLM chọn tool → code chạy tool → trả kết quả → LLM trả lời.
3. Để code tính tiền, không để LLM tính. Đối chiếu kết quả với [lib/calc.ts](../lib/calc.ts).

Câu hỏi mẫu: *"Air Blade 2019 đi 300 km hết bao nhiêu tiền?"*

**RAG**

1. Trích văn bản tài liệu đăng kiểm và thông cáo giá, chia theo mục, giữ tên file cùng số trang.
2. Tạo embedding, lưu pgvector, lấy 5 đoạn gần nhất.
3. Trả lời kèm nguồn và từ chối khi không đủ thông tin.

**Phải trả lời được**

- RAG khác fine-tune thế nào?
- Chọn kích thước chunk ra sao?
- Vì sao giá và chi phí dùng tool thay vì RAG?
- Giảm hallucination bằng cách nào?

### Tuần 6: LangGraph, đánh giá và deploy

1. Chuyển code tự viết sang LangChain và LangGraph theo luồng: phân loại câu hỏi → gọi tool hoặc tìm tài liệu → trả lời → kiểm tra nguồn.
2. Tạo 50 câu hỏi có đáp án, gồm cả câu không thể trả lời.
3. Đo tỷ lệ tìm đúng tài liệu, chọn đúng tool, đúng con số, độ trễ và chi phí.
4. Đóng gói Docker, gắn vào ứng dụng Next.js và deploy.

**Phải trả lời được**

- LangGraph giải quyết điều gì mà vòng lặp tự viết chưa có?
- Câu trả lời sai do bước tìm kiếm hay do LLM, làm sao biết?
- Làm sao phát hiện chất lượng giảm sau khi đổi prompt hoặc mô hình?

### Tuần 7: ML và MLOps

1. Dự đoán thời gian chuyến đi. Chia dữ liệu **theo thời gian**: tháng 1 để train, tháng 2 để tinh chỉnh, tháng 3 để kiểm tra.
2. Chỉ dùng thông tin biết trước khi xe chạy. Không dùng giờ trả khách, tổng tiền hay `trip_distance` thực tế, vì đó là rò rỉ dữ liệu.
3. So sánh bằng MAE: trung vị theo tuyến (baseline), mô hình tuyến tính của scikit-learn và XGBoost.
4. Ghi thí nghiệm vào MLflow, tạo API `/predict`.
5. Tạo một báo cáo so sánh phân phối dữ liệu mới với dữ liệu train.
6. Airflow train lại; chỉ thay mô hình khi bản mới tốt hơn.

**Phải trả lời được**

- Data leakage là gì? Cho ví dụ trong project này.
- Vì sao cần baseline và chia dữ liệu theo thời gian?
- Nhận biết và xử lý overfitting thế nào?
- Data drift khác concept drift ra sao?

## 5. Đối chiếu với JD

### Data Engineer

| Tiêu chí | Tuần | Mức đạt được |
|---|---|---|
| Git, Python, pandas, bash | 1 | Có thực hành |
| SQL, tối ưu query và index | 1–3 | Có số đo trước và sau |
| ETL/ELT, data lake, data warehouse | 1–3 | Có thực hành |
| Airflow | 2 | Có thực hành |
| Spark batch và Structured Streaming | 3–4 | Có thực hành, luồng là mô phỏng |
| Kafka | 4 | Một ngày thực hành, một broker trên máy |
| S3, IAM, Athena, Glue | 4 | Một ví dụ cho mỗi dịch vụ |
| MWAA | 4 | Chỉ ở mức khái niệm |
| Data governance, bảo mật | 3 | Cơ bản |
| Khái niệm ML | 7 | Có thực hành |

### Generative AI

| Tiêu chí | Tuần |
|---|---|
| LLM, prompt engineering, tool calling | 5 |
| RAG, embedding, vector database | 5 |
| LangChain, LangGraph | 6 |
| LoRA, QLoRA | Ngoài 7 tuần, học ở phần Mở rộng |

### ML Engineer

| Tiêu chí | Tuần |
|---|---|
| Scikit-learn, XGBoost | 7 |
| Feature engineering, tuning, evaluation | 7 |
| MLflow, serving, monitoring, MLOps | 7, ở mức cơ bản |

### Project không thay thế được

- Yêu cầu 6 tháng–1 năm kinh nghiệm. Vẫn nên nộp, project chỉ bù được một phần.
- Mức "thành thạo". Trong CV hãy ghi **"đã xây dựng project với…"**.
- Kỹ năng làm việc nhóm và giao tiếp tiếng Anh.

## 6. Cách học để phỏng vấn

Mỗi tuần làm đủ bốn bước, chưa qua bước 4 thì chưa sang tuần mới:

1. **Làm** bản nhỏ nhất chạy được.
2. **Phá** nó: ngắt mạng, đưa dữ liệu sai, chạy hai lần.
3. **Đo** một con số trước và sau khi cải thiện.
4. **Giải thích** trong 2 phút mà không nhìn code: vấn đề, cách làm, lý do chọn, hạn chế.

**Tự viết phần lõi hay bị hỏi:** SQL, parser, DAG, job Spark, RAG, đánh giá mô hình. Có thể nhờ công cụ hỗ trợ phần cấu hình như Docker, CI và khung thư mục.

**Chuẩn bị hồ sơ**

- CV Data Engineer nhấn vào pipeline, mô hình dữ liệu và chất lượng dữ liệu.
- CV AI Engineer nhấn vào RAG, đánh giá, mô hình và API.
- README có sơ đồ, số liệu, hạn chế và video demo 2–3 phút.
- Từ hết tuần 3, nộp đơn hằng tuần và chỉnh lộ trình theo phản hồi phỏng vấn.

## 7. Khi bị chậm

Lịch gần như không có thời gian dự phòng. Cắt theo thứ tự:

1. Glue
2. Báo cáo drift và train lại tự động
3. LangGraph
4. Kafka, rồi đến streaming

**Không cắt** SQL, Airflow, dbt, Spark batch, tool calling, RAG và phần đánh giá.

Nếu chỉ có khoảng 15 giờ/tuần, làm tuần 1–3 và 5–6 trước, mỗi tuần kéo thành hai (khoảng 10 tuần).

**Chưa cần thêm vào project:** Kubernetes, fine-tune LLM, multi-agent, dashboard.

## 8. Lưu ý khi công khai project

- Kiểm tra điều khoản của các nguồn đã thu thập trước khi công khai dữ liệu. Nếu chưa rõ, chỉ đưa một tập mẫu nhỏ.
- Không đưa `.env`, khóa API, khóa AWS hoặc dữ liệu gốc lên Git.
- Giữ tần suất thu thập thấp và dừng khi nguồn không cho phép.
