# API

Viết bằng FastAPI, đọc [kho dữ liệu](../warehouse/README.md) bằng role `mart_reader` nên không sửa được gì trong đó.

| API | Việc |
|---|---|
| `GET /vehicles?q=ab 2019` | Tìm xe. Gõ tắt, không dấu hay đảo thứ tự đều được |
| `GET /prices?province=Nghệ An` | Giá xăng dầu đang áp dụng ở một tỉnh |
| `GET /cost?vehicle=air blade 2019&km=300` | Số lít và số tiền của một chuyến đi |
| `POST /chat` | Hỏi [trợ lý AI](../assistant/README.md) |
| `GET /predict?pickup=161&dropoff=132&at=2026-10-15T17:30` | [Thời gian của một chuyến taxi](../ml/README.md) ở New York |

## Chạy

Kho dữ liệu phải có sẵn, xem [pipelines](../pipelines/README.md) và [warehouse](../warehouse/README.md).

```powershell
.\.venv\Scripts\python.exe -m uvicorn api.main:app --port 8000
```

Hoặc trong Docker:

```powershell
docker compose --profile api up -d --build --wait api
```

Mở [tài liệu API](http://localhost:8000/docs) để gọi thử. Để ứng dụng web có mục **Hỏi trợ lý**, đặt `ASSISTANT_URL=http://127.0.0.1:8000` trong `.env` rồi khởi động lại.

## Một công thức, hai ngôn ngữ

Ứng dụng tính tiền bằng TypeScript trong [lib/calc.ts](../lib/calc.ts), API tính bằng Python trong [cost.py](cost.py). Để hai bên không lệch nhau, [cost_cases.json](../tests/cost_cases.json) giữ các trường hợp mẫu và đáp án. Cả hai bộ test đều đọc file này, nên sửa công thức ở một bên mà quên bên kia thì CI báo lỗi.

## Giới hạn

- Chưa có đăng nhập. Cổng chỉ mở cho máy này. Ứng dụng web gọi API từ phía máy chủ và giới hạn 20 câu hỏi mỗi phút.
- Mỗi yêu cầu mở một kết nối PostgreSQL mới. Đủ cho một máy, nhiều người dùng thì cần connection pool.
- Trợ lý trả lời cùng lúc tối đa hai câu vì chỉ có một GPU. Câu thứ ba chờ 30 giây rồi báo bận.
