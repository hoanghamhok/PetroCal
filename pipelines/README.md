# Pipelines

Thu thập giá xăng từ WebGia, lưu HTML gốc, làm sạch rồi nạp vào kho dữ liệu PostgreSQL.

Chạy từ thư mục gốc của dự án, trong PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r pipelines/requirements.txt
```

Kho dữ liệu là service `warehouse` trong `compose.yaml`, cổng 55433, tách khỏi database của ứng dụng. Đặt `WAREHOUSE_PASSWORD` trong `.env` rồi chạy:

```powershell
docker compose up -d --wait warehouse
```
