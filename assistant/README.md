# Trợ lý hỏi đáp

![Trợ lý trả lời ba câu hỏi trong ứng dụng](../docs/assistant.png)

Trả lời bằng tiếng Việt về tiền xăng của chuyến đi, giá xăng dầu, mức tiêu hao của xe, quy định đăng kiểm và các kỳ điều hành giá. Mọi câu trả lời kèm nguồn. Không đủ thông tin thì từ chối.

Mô hình `qwen3:4b` chạy bằng [Ollama](https://ollama.com) ngay trên máy (GTX 1660 Ti, 6 GB), không tốn phí và câu hỏi không gửi ra ngoài.

```text
                        ┌─► gọi một công cụ ─────┐
câu hỏi ─► phân loại ───┤                        ├─► viết ─► kiểm tra ─► trả lời kèm nguồn
                        └─► tìm 5 đoạn văn bản ──┘    ▲          │
                                                      └─ sai ────┴─ vẫn sai ─► từ chối
```

## Chạy

```powershell
ollama pull qwen3:4b-instruct-2507-q4_K_M
ollama pull bge-m3
.\.venv\Scripts\python.exe -m assistant.ingest
.\.venv\Scripts\python.exe -m assistant.graph Air Blade 2019 đi 300 km hết bao nhiêu tiền?
```

`ingest` tải bốn văn bản trong [sources.json](sources.json) rồi nạp vào PostgreSQL, mất khoảng hai phút. [API](../api/README.md) có `POST /chat`, và ứng dụng web có mục **Hỏi trợ lý**.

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

## Vòng lặp tự viết và LangGraph

[agent.py](agent.py) là vòng lặp tự viết: LLM tự quyết định gọi công cụ nào và lúc nào dừng. [graph.py](graph.py) viết lại bằng LangGraph, mỗi bước là một node nên không bước nào bị bỏ qua:

- mỗi loại câu hỏi có đúng một công cụ;
- tham số mà câu hỏi không nhắc tới bị bỏ đi, vì LLM từng tự thêm 4 người, 500 kg và bật điều hòa cho một chuyến về quê;
- câu trích phải có thật trong văn bản, và mọi con số trong câu trả lời phải có trong dữ liệu. Sai thì viết lại một lần, vẫn sai thì từ chối.

Hỏi tiền xăng của một xe chưa có mức tiêu hao thì trợ lý nói rõ như vậy, không lấy một xe tên gần giống để tính thay.

## Kết quả

Chấm bằng [code](evals/run.py), không nhờ LLM chấm hộ. Đáp án về tiền và giá được tính lại từ kho dữ liệu lúc chấm.

| | 30 câu mới: đúng | 30 câu mới: khẳng định sai | 50 câu: đúng | Thời gian: giữa / 95% |
|---|---|---|---|---|
| Vòng lặp tự viết | 20 | 6 | 38 | 4,2 / 13,6 giây |
| LangGraph | **26** | **0** | **49** | 3,5 / 13,4 giây |

- **Hai bộ câu hỏi.** Lần đầu chấm [50 câu](evals/questions.json), LangGraph đúng 39 và vòng lặp đúng 26. Code được sửa sau khi xem các lỗi đó, nên con số 49 hơi lạc quan. [30 câu mới](evals/fresh.json) được viết sau khi sửa xong, và lần đầu chấm thì LangGraph đúng 25, vòng lặp đúng 19.
- **Lỗi mà bộ chấm không thấy.** Dùng thử và đọc từng câu trả lời mới lộ ra hai lỗi. Trợ lý lấy số lít của cả chuyến làm mức tiêu hao "mỗi 100 km": tổng tiền vẫn đúng nên vẫn được điểm. Hỏi "Toyota Innova" thì nó tính cho Innova Cross, còn "Honda SH" thì ra Honda Scoopy Fashion vì "sh" nằm trong "fashion": đáp án mẫu dùng chung hàm tìm xe nên sai theo. Cả hai đã được sửa và có test, bảng trên là điểm sau khi sửa.
- **LangGraph sai thì từ chối.** Cả bốn câu sai trong 30 câu mới đều là "Tôi không có thông tin". Vòng lặp tự viết thì khẳng định sai: bảo taxi 6 năm tuổi đăng kiểm 12 tháng một lần, trong khi quy định là 6 tháng.
- **Biết sai ở bước nào.** Mỗi câu sai được ghi là do chọn công cụ, do tìm không ra đoạn đúng hay do LLM đọc sai. Trong 30 câu mới, hai câu tìm không ra đoạn đúng, một câu LLM đọc sai và một câu phân loại nhầm.
- **Chi phí.** Mỗi câu dùng khoảng 1.600 token đọc và 140 token viết, chạy trên máy nên không tốn tiền.

```powershell
.\.venv\Scripts\python.exe -m assistant.evals.retrieval
.\.venv\Scripts\python.exe -m assistant.evals.run --flow graph --file questions
```

Chạy lại hai lệnh này mỗi khi đổi prompt hoặc mô hình. Muốn sửa prompt thì dùng `--file dev`, để các bộ còn lại không bị "học thuộc".

## Giới hạn

- Câu hỏi về tài liệu thường mất 7–13 giây, vì GPU 6 GB phải đọc hơn 2.000 token.
- Chỉ hỏi tên dòng xe, ví dụ "Honda SH", thì trợ lý tự chọn một phiên bản có số liệu và ghi rõ tên bản đó.
- Chỉ có một thông tư và ba thông báo giá. Hỏi về mức phạt hay phí đăng kiểm thì bị từ chối.
- Mỗi câu được trả lời riêng, không nhớ câu trước.
