# Đưa PetroCal lên mạng miễn phí

Ứng dụng web và API chạy trên [Render](https://render.com), dữ liệu nằm trên [Neon](https://neon.com). Cả hai đều có gói miễn phí.

> Chưa triển khai thật, vì cần tài khoản riêng ở từng dịch vụ. Phần cuối ghi rõ đã thử những gì trên máy.

## 1. Database

Tạo project trên Neon, chọn PostgreSQL 18 và vùng Singapore. Copy địa chỉ kết nối trực tiếp, tức là tắt **Connection pooling**.

Nạp dữ liệu cho ứng dụng, trong PowerShell:

```powershell
$env:DATABASE_URL = "postgresql://..."
npm.cmd run db:setup
Remove-Item Env:DATABASE_URL
```

Nếu muốn có trợ lý, chép thêm kho dữ liệu, trong Git Bash:

```sh
PUBLISH_URL="postgresql://..." bash warehouse/publish.sh
```

Script này chép khoảng 10 MB và tạo role `mart_reader` chỉ đọc được, dùng mật khẩu `MART_READER_PASSWORD` trong `.env`. Chạy lại mỗi khi muốn cập nhật giá cho trợ lý. Giá trong ứng dụng web thì tự cập nhật.

## 2. Ứng dụng

Trên Render chọn **New → Blueprint** rồi nối với repo. Render đọc [render.yaml](../render.yaml) và hỏi các giá trị còn thiếu:

| Biến | Giá trị |
|---|---|
| `DATABASE_URL` | Địa chỉ Neon ở bước 1 |
| `ASSISTANT_URL` | Địa chỉ của `petrocal-api` sau khi nó chạy xong. Bỏ trống thì mục **Hỏi trợ lý** bị ẩn |
| `WAREHOUSE_HOST` | Tên máy trong địa chỉ Neon, dạng `ep-....neon.tech` |
| `MART_READER_PASSWORD` | Lấy trong `.env` trên máy |
| `LLM_*`, `EMBED_MODEL` | Xem bước 3 |

Chưa cần trợ lý thì xóa khối `petrocal-api` trong `render.yaml`.

## 3. Mô hình cho trợ lý

Gói miễn phí không có GPU nên không chạy được Ollama. Cần một dịch vụ có API kiểu OpenAI, mô hình biết gọi công cụ và embedding 1024 chiều. Ví dụ [Cloudflare Workers AI](https://developers.cloudflare.com/workers-ai/configuration/open-ai-compatibility/) có hạn mức miễn phí mỗi ngày và có sẵn `@cf/baai/bge-m3`.

Điền `LLM_*` và `EMBED_MODEL` vào `.env` trên máy trước, rồi nạp lại tài liệu và chấm điểm lại:

```powershell
.\.venv\Scripts\python.exe -m assistant.ingest
.\.venv\Scripts\python.exe -m assistant.evals.run --flow graph --file questions
```

Các điểm số trong [README của trợ lý](../assistant/README.md) chỉ đúng với mô hình chạy trên máy. Điểm mới ổn thì chép lại kho dữ liệu như bước 1.

## Giới hạn

- Render cho ứng dụng ngủ sau 15 phút không ai dùng. Lượt mở tiếp theo phải chờ khoảng một phút.
- API chưa có đăng nhập. Ai biết địa chỉ cũng gọi được và có thể dùng hết hạn mức LLM trong ngày.
- `GET /predict` báo chưa có mô hình, vì file mô hình không nằm trên Git.

## Đã thử trên máy

- Cài và build ứng dụng bằng đúng lệnh trong `render.yaml`, chạy với database mới. 10/10 kiểm thử trình duyệt đạt, dùng 152 MB bộ nhớ.
- Chép kho dữ liệu sang một PostgreSQL khác bằng tài khoản không phải quản trị. Lỗi giữa chừng thì dữ liệu cũ còn nguyên.
- Chạy API với giới hạn của gói miễn phí, 512 MB bộ nhớ và 0,1 CPU: khởi động 28 giây, dùng 126 MB, trả lời câu hỏi về tài liệu trong 23 giây.
