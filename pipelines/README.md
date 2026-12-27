# Thu thập và nạp dữ liệu

Tải bảng giá xăng của WebGia, lưu HTML gốc, đọc giá rồi nạp vào vùng `raw` của kho dữ liệu cùng danh mục xe.

| File | Việc |
|---|---|
| `fetch.py` | Tải trang, lưu nguyên HTML vào `data/raw/webgia/<ngày>/<giờ>.html` |
| `parse.py` | Đọc giá từ HTML. Thiếu bảng, sai định dạng, trùng dòng hoặc ngày ở tương lai thì báo lỗi |
| `load.py` | Nạp giá và danh mục xe, mỗi file một transaction |
| `alerts.py` | Gửi cảnh báo khi Airflow lỗi |
| `run.sh` | Chạy cả ba bước |

## Chạy

Từ thư mục gốc của dự án, trong PowerShell. Đặt bốn mật khẩu của kho dữ liệu trong `.env` theo `.env.example` trước.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
docker compose up -d --wait warehouse
```

Trong Git Bash, Linux hoặc macOS:

```sh
bash pipelines/run.sh
```

## Vì sao làm vậy

- **Lưu HTML gốc.** Trang chỉ hiện giá mới nhất. Khi sửa parser, `python -m pipelines.load` đọc lại toàn bộ file đã lưu.
- **Chạy lại không trùng.** Khóa chính của `raw.fuel_price` gồm đường dẫn file, sản phẩm và vùng, nạp bằng `ON CONFLICT DO NOTHING`.
- **Lỗi giữa chừng không để lại dữ liệu dở.** Mỗi file là một transaction. Danh mục xe được thay toàn bộ trong một transaction.
- **Giữ mọi lần thu thập.** Bảng giá của ứng dụng ghi đè khi lấy lại trong ngày, bảng này thì không. dbt chọn bản mới nhất.
