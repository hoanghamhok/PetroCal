# Ngữ cảnh đoạn chat, dùng để tiếp tục ở máy khác

Bản tóm tắt cuộc trò chuyện về việc phát triển PetroCal để nộp Data Engineer và AI Engineer, cập nhật ngày 24/12/2026. Đây không phải bản chép nguyên văn. Kế hoạch chi tiết nằm ở [roadmap.md](roadmap.md).

## Cách tiếp tục

Trên máy khác, lấy đúng nhánh tài liệu:

```powershell
git clone -b docs/learning-roadmap https://github.com/hoanghamhok/PetroCal.git
```

Nếu đã có repo:

```powershell
git fetch origin
```

```powershell
git switch docs/learning-roadmap
```

Mở Claude Code trong thư mục repo rồi dán:

```text
Đọc docs/chat-context.md và docs/roadmap.md để nắm bối cảnh, rồi tiếp tục hướng dẫn tôi.
Tôi tự viết phần lõi; bạn dựng cấu hình, review code, gỡ lỗi và hỏi lại như nhà tuyển dụng.
Kiểm tra trạng thái repo trước, sau đó dựng khung tuần 1.
```

Nếu dùng một công cụ chat không đọc được repo, hãy đính kèm cả hai file rồi dán đoạn trên.

## Mục tiêu của tôi

- Dùng **một project** cho cả hồ sơ Data Engineer và AI Engineer, mức fresher–junior.
- Nắm chắc kiến thức cốt lõi trong JD để trả lời phỏng vấn, không chỉ có project chạy được.
- Hoàn thành trong **6–7 tuần**.

## Các quyết định đã chốt

| Chủ đề | Quyết định |
|---|---|
| Project | Phát triển tiếp PetroCal, không làm project mới |
| Phạm vi | 4 module: data pipeline, big data, trợ lý AI, ML |
| Computer Vision | Bỏ khỏi project này, sẽ làm riêng sau |
| Thời gian | 7 tuần, cần khoảng 30–35 giờ/tuần |
| Tài liệu | Giữ ở nhánh `docs/learning-roadmap`, chưa đưa vào `main` |

## Các đề xuất đang áp dụng

- Generative AI là hướng AI chính, ML Engineer là hướng phụ.
- Có Spark trong lộ trình vì cả hai JD Data Engineer đều nhắc đến. Dùng NYC Taxi vì dữ liệu xe quá nhỏ cho Spark.
- Tôi tự viết SQL, parser, DAG, job Spark, RAG và phần đánh giá. Trợ lý viết Docker, CI và khung thư mục.
- LoRA/QLoRA, Kafka, Kubernetes, multi-agent và dashboard chưa cần làm.
- Chưa chốt nhà cung cấp LLM, mô hình embedding và nơi deploy.

## JD đã đối chiếu

**Data Engineer 1**
- 6 tháng–1 năm kinh nghiệm; Git; SQL và tối ưu cơ bản; Python
- Khái niệm ETL/ELT, data lake, data warehouse; Airflow
- Điểm cộng: PySpark; S3, Glue, Athena, MWAA, IAM; ML cơ bản

**Data Engineer 2**
- Thành thạo SQL và tối ưu index; Python (pandas, PySpark); bash
- Spark batch và Structured Streaming; Airflow, Prefect hoặc Dagster
- Data governance và bảo mật thông tin

**AI Engineer**
- Generative AI: LLM, RAG, LangChain, LangGraph, embedding, vector database, prompt engineering, tool calling, LoRA/QLoRA
- ML Engineer: Scikit-learn, XGBoost, feature engineering, tuning, evaluation, MLflow, serving, monitoring, MLOps

## Hiện trạng project

- Ứng dụng Next.js, TypeScript, Prisma và PostgreSQL. Crawler giá xăng nằm ở `lib/sync.ts`, chạy mỗi 30 phút trong server.
- Bảng giá ghi đè khi lấy lại trong cùng ngày và không lưu HTML gốc. Đây là vấn đề tuần 1 giải quyết.
- Chưa có pipeline Python, dbt, Airflow, Spark, FastAPI, RAG hay CI. **Tuần 1 chưa bắt đầu.**

### Phần code chưa có trên GitHub

Tại thời điểm viết file này, một phần code chỉ nằm trên **máy ban đầu**, chưa commit:

- Mô hình ước lượng tiêu hao: `lib/engine.ts`, `scripts/train.ts`, `models/`, `tests/training.test.ts`
- Công cụ đo tiêu hao: `components/rate-tools.tsx`, `lib/fill-ups.ts`, `e2e/rates.spec.ts`
- Dữ liệu và script: `prisma/enrichment.json`, `scripts/data/`, `scripts/start-local-db.mjs`
- Các sửa đổi trong README, giao diện, `lib/calc.ts`, `lib/catalogue.ts`, `lib/vehicles.ts`, `package.json`, cấu hình và test

Số liệu tham khảo từ bản trên máy ban đầu: 17.268 bản ghi xe, khoảng 79% thiếu mức tiêu hao; mô hình xe máy có MAE 0,35 so với baseline 0,84 L/100 km.

Máy khác vẫn làm được crawler và parser của tuần 1 vì `lib/sync.ts` đã có trên GitHub. Phần code trên phải được commit và đẩy lên từ máy ban đầu. File `.env` không nằm trên Git, cần tạo lại từ `.env.example`.

## Việc tiếp theo

1. Trên máy ban đầu: đưa phần code chưa commit lên một nhánh riêng tạo từ `main`.
2. Dựng khung tuần 1: thư mục `pipelines/`, service PostgreSQL riêng, file HTML và test mẫu.
3. Tự viết `fetch.py`, lưu được một file HTML gốc, rồi nhờ review.
4. Viết `parse.py` cùng 5 test, sau đó nạp dữ liệu sao cho chạy lại không sinh trùng.
