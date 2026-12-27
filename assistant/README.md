# Trợ lý hỏi đáp

Trả lời bằng tiếng Việt về tiền xăng của chuyến đi, giá xăng dầu, mức tiêu hao của xe, quy định đăng kiểm và các kỳ điều hành giá. Mọi câu trả lời kèm nguồn. Không đủ thông tin thì từ chối.

Mô hình `qwen3:4b` chạy bằng [Ollama](https://ollama.com) ngay trên máy (GTX 1660 Ti, 6 GB), không tốn phí và câu hỏi không gửi ra ngoài.

```text
câu hỏi ─► LLM chọn công cụ ─► code chạy công cụ ─► LLM trả lời, kèm nguồn
             ▲                      │
             └──────────────────────┘ lặp tới khi đủ dữ liệu
```

## Chạy

```powershell
ollama pull qwen3:4b-instruct-2507-q4_K_M
ollama pull bge-m3
.\.venv\Scripts\python.exe -m assistant.ingest
.\.venv\Scripts\python.exe -m assistant.agent Air Blade 2019 đi 300 km hết bao nhiêu tiền?
```

`ingest` tải bốn văn bản trong [sources.json](sources.json) rồi nạp vào PostgreSQL, mất khoảng hai phút. [API](../api/README.md) có `POST /chat`.

Muốn dùng dịch vụ khác thì điền `LLM_*` và `EMBED_MODEL` trong `.env`, miễn là dịch vụ đó có API kiểu OpenAI và embedding 1024 chiều. Phần này mới chỉ thử với Ollama.

## Tiền và giá do code tính

LLM chỉ chọn công cụ và điền tham số. [Công cụ](tools.py) đọc kho dữ liệu, tính bằng đúng công thức của ứng dụng rồi trả con số về. Để LLM tự tính thì sai: với Air Blade 2019 đi 300 km, nó ra 106.763 đ trong khi đáp án là 106.863 đ.

## Tìm trong văn bản

- **Chia đoạn theo điều, khoản** của văn bản, không cắt theo số chữ. Mỗi đoạn nhớ tên mục và số trang để dẫn nguồn.
- **Bảng được viết lại thành câu.** Dòng "12" trong bảng chu kỳ kiểm định trở thành "Ô tô chở người đến 08 chỗ… không kinh doanh vận tải; thời gian sản xuất trên 07 năm đến 20 năm; chu kỳ định kỳ: 12".
- **Đoạn đưa cho LLM có thêm câu dẫn** của điều, khoản chứa nó. Ví dụ một mục trong danh sách ngoại lệ luôn đi kèm câu "trừ các trường hợp sau". Câu dẫn không nằm trong phần tạo embedding, vì khi thử thì các đoạn cùng khoản trở nên quá giống nhau và tìm kém đi.
- **Từ người dùng hay nói được bổ sung từ của luật**: "đăng kiểm" thêm "kiểm định", "xe máy" thêm "xe mô tô".

Tỷ lệ câu hỏi có đoạn đúng nằm trong 5 đoạn tìm được:

| Cách làm | 20 câu dùng khi chỉnh | 16 câu để thi |
|---|---|---|
| e5-small | 16 | 11 |
| bge-m3 | 19 | 13 |
| bge-m3, chia bảng theo nhóm xe và bổ sung từ của luật | **20** | **15** |
