# PetroCal

[![CI](https://github.com/hoanghamhok/PetroCal/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/hoanghamhok/PetroCal/actions/workflows/ci.yml)

Ứng dụng tiếng Việt để tính chi phí đi xe, suy ra số km từ ngân sách và chia tiền. Dùng Next.js App Router, TypeScript, Tailwind CSS, thành phần Button theo shadcn/ui, Radix Dialog, Lucide, React Hook Form, Zod, Prisma và PostgreSQL. Font Be Vietnam Pro được phục vụ cục bộ.

<img src="docs/demo.webp" alt="Tính tiền xăng cho chuyến đi 300 km bằng Air Blade 2019, hỏi trợ lý đúng chuyến đó rồi hỏi chu kỳ đăng kiểm ô tô" width="820">

Ảnh quay trên ứng dụng và trợ lý thật, đã cắt bớt thời gian chờ trả lời.

## Nền tảng dữ liệu và AI

Phía sau ứng dụng là một hệ thống thu thập giá xăng dầu, dựng kho dữ liệu, xử lý dữ liệu lớn, trả lời câu hỏi bằng AI và dự đoán thời gian chuyến đi. Tất cả chạy trên một máy, không dùng dịch vụ trả phí.

```mermaid
flowchart TB
  price[Giá xăng dầu<br>và danh mục xe] --> raw
  doc[Thông tư đăng kiểm<br>và thông báo giá] --> rag
  taxi[11,6 triệu<br>chuyến taxi] --> spark[Spark]
  taxi --> kafka[Kafka và<br>Spark streaming] --> raw
  subgraph pg [PostgreSQL + pgvector]
    raw[Dữ liệu gốc] -- dbt --> marts[Bảng phân tích]
    rag[Đoạn văn và vector]
  end
  spark --> model[Mô hình XGBoost]
  marts --> api
  rag --> api
  model --> api[FastAPI và LangGraph]
  llm[Qwen3 chạy trên máy] <--> api
  api --> app[Ứng dụng Next.js]
```

| Phần | Làm gì | Kết quả đo được |
|---|---|---|
| [Thu thập](pipelines/README.md) | Tải giá mỗi ngày, giữ HTML gốc, nạp vào PostgreSQL | Chạy lại không sinh dữ liệu trùng |
| [Kho dữ liệu](warehouse/README.md) | dbt dựng fact và dimension, Airflow chạy theo lịch | Index đưa một truy vấn trên 4,1 triệu dòng từ 67 ms xuống 1 ms |
| [Spark](spark/README.md) | Làm sạch 11,6 triệu chuyến taxi New York | Tối ưu join và ghi file: từ 51–60 giây xuống 16–19 giây |
| [Kafka và streaming](spark/README.md#streaming) | Đếm chuyến theo từng khung 15 phút | Giết job giữa chừng rồi chạy tiếp, cả 8.647 ô vẫn khớp |
| [API](api/README.md) | Tìm xe, xem giá, tính tiền, dự đoán | Cùng công thức với ứng dụng, có bộ đáp án chung để kiểm tra |
| [Trợ lý AI](assistant/README.md) | Trả lời kèm nguồn, không đủ thông tin thì từ chối | Đúng 26/30 câu mới, 4 câu còn lại từ chối, không câu nào khẳng định sai |
| [Dự đoán thời gian](ml/README.md) | XGBoost, tự học lại mỗi tháng | Sai trung bình 3,9 phút, cách đoán bằng trung vị sai 5,0 phút |

<img src="docs/assistant.png" alt="Trợ lý trả lời ba câu hỏi trong ứng dụng, có nguồn và số trang" width="420">

Bắt đầu từ [phần thu thập](pipelines/README.md). Ứng dụng vẫn chạy được một mình, khi đó mục **Hỏi trợ lý** bị ẩn.

**Giới hạn**

- Luồng Kafka phát lại dữ liệu cũ như thể đang xảy ra, không phải nguồn thời gian thực.
- Dữ liệu taxi New York dùng để làm việc với dữ liệu lớn, không tham gia tính tiền xăng.
- Trợ lý cần [Ollama](https://ollama.com) và GPU. Một câu hỏi về tài liệu mất 7–13 giây.
- Chưa có bản chạy thử trên mạng. Xem [cách đưa lên mạng miễn phí](docs/deploy.md).

## Khởi động

Dùng Node.js 22.15 trở lên trong nhánh 22, npm và Docker Compose v2 hoặc PostgreSQL có sẵn. Từ thư mục dự án, tạo `.env` từ `.env.example` nếu chưa có. Thay cả hai chỗ `replace_me` bằng cùng mật khẩu ngẫu nhiên gồm chữ và số. Nếu dùng PostgreSQL riêng, chỉ cần đặt `DATABASE_URL` trỏ tới database dành riêng cho PetroCal và bỏ qua lệnh Docker.

```sh
npm ci
docker compose up -d --wait db
npm run db:setup
npm run dev
```

Mở [PetroCal](http://localhost:3000). Trên PowerShell có thể dùng `npm.cmd`. Khi chạy production, dùng `npm run build` rồi `npm start`. Giữ tiến trình Node hoạt động để đồng bộ tự động. Lệnh `npm run db:setup` tạo Prisma Client, áp dụng migration và nhập lại danh mục theo ID. `npm run sync` lấy giá ngay. Không đưa `.env`, dữ liệu PostgreSQL hoặc nhật ký lên Git.

### Máy Windows đã thiết lập trong lần triển khai này

Cụm PostgreSQL 18 riêng nằm ở `.pg`, chỉ lắng nghe trên 127.0.0.1 cổng 55438. Khi DATABASE_URL trỏ đến database petrocal tại địa chỉ này, npm tự bật cụm nếu cần. Mở PowerShell trong thư mục dự án và chạy

```powershell
npm.cmd run dev
```

Dừng cụm này bằng `pg_ctl.exe -D .pg stop` từ cùng thư mục với đường dẫn thực thi như trên. Thư mục `.pg` và `.tmp` chỉ có ở máy đã cấu hình, không nằm trong mã nguồn.

## Ước lượng và đo mức tiêu hao

Chọn xe rồi bấm **Đo tiêu hao thực tế** hoặc **Đo hoặc ước lượng tiêu hao** dưới ô L/100 km. Với xe xăng thiếu thông số, có thể chọn **Theo dung tích**, nhập cc rồi xem khoảng tham khảo trước khi áp dụng. Với ô tô, mức này được hiệu chỉnh theo hãng nếu hãng có đủ mẫu. Không tự điền dung tích từ tên phiên bản hoặc năm đăng ký. Nếu không có đủ mẫu gần dung tích đã nhập, hãy đo thực tế hoặc nhập tay.

- **Đo thực tế**. Nhập hai chỉ số công-tơ-mét khi đổ đầy bình và tổng số lít mua sau mốc đầu đến hết mốc cuối. Mức đo là 100 × tổng lít / tổng km của các quãng đã lưu. Khi chọn dùng mức này, mọi hệ số trở về 1 và các kịch bản giao thông được ẩn. Các lần đo phải theo thứ tự, không được chồng lấn. Hãy dùng cho những chuyến có điều kiện tương tự.
- **Nhập tay**. Bỏ hệ số tình trạng xe để tránh cộng hao mòn hai lần. Các hệ số hành trình khác vẫn áp dụng. Chọn chế độ đo nếu cần bỏ toàn bộ hệ số.
- Lịch sử đo lưu riêng trên trình duyệt theo ID phiên bản xe, không gửi lên máy chủ. Hai chiếc cùng phiên bản dùng chung ID, nên chỉ lưu cho một chiếc. Mở công cụ đo để áp dụng lại lịch sử khi chọn lại xe. Đặt lại biểu mẫu giữ lịch sử đo. Xóa lần cuối trong công cụ đo hoặc xóa dữ liệu trang nếu muốn bỏ lịch sử.

Chạy `npm run train` để huấn luyện lại sau khi cập nhật hai tệp JSON. Chạy `npm run train:check` để phát hiện mô hình hoặc báo cáo không khớp dữ liệu. Xem [phương pháp và giới hạn](models/README.md) và [kết quả kiểm thử](models/evaluation.json).

## Dữ liệu và giới hạn

- [Danh mục ban đầu](prisma/vehicles.json) gồm 52 xe máy và 44 ô tô của 14 hãng, gồm một số đời cũ. Đây là danh mục chọn lọc. Mỗi bản ghi có liên kết và ngày tra cứu. Nguồn gồm [Honda](https://www.honda.com.vn/xe-may/san-pham/vision?changeVersionFlag=2025), [Yamaha](https://yamaha-motor.com.vn/xe/xe-tay-ga/), [Toyota](https://www.toyota.com.vn/tin-tuc/thong-tin-bo-tro/xe-toyota-45596), [SYM](https://www.sym.com.vn/san-pham/elite-50-17.html), Piaggio, [VnExpress V-Car](https://vnexpress.net/oto-xe-may/v-car) và Medicar. Số liệu nguồn thứ cấp cần đối chiếu với nhãn xe. Trường trống là chưa xác minh. Đời xe là năm phiên bản khi nguồn có ghi. Loại xăng/dầu chỉ phân nhóm, không xác nhận tương thích ethanol hoặc trị số RON cho từng đời. Kiểm tra sổ tay xe. Sửa JSON rồi chạy `npm run seed` để cập nhật. Seed giữ các ID đã có và không xóa bản ghi cũ.
- [Danh mục mở rộng](prisma/catalog.json) có các năm từ 2006 đến 2026, chưa bao quát mọi phiên bản lưu hành. Mỗi mục ghi đường dẫn nguồn trong `source`. Các mã `bb-`, `vb-`, `vc-` lấy thông số từng phiên bản từ [Bonbanh](https://bonbanh.com/thong-so-ky-thuat-xe-toyota-innova-nam-2006), [V-Bike](https://vnexpress.net/oto-xe-may/v-bike/dong-xe/honda-vision-16) và [V-Car](https://vnexpress.net/oto-xe-may/v-car). Với `vr-`, năm là năm công bố của [Cục Đăng kiểm Việt Nam](https://www.vr.org.vn/Pages/thong-bao.aspx?ItemID=2229). Với `dk-` năm đăng ký lấy từ tin xe máy. Với `ad-` năm theo tin rao. Các năm này có thể khác năm sản xuất. Hai nhóm tin rao chỉ bổ sung dữ liệu nhận dạng, có thể có sai sót và cần người dùng nhập L/100 km. Các xe có thông số cũng cần kiểm tra với nhãn xe thực tế.
- [Dữ liệu bổ sung](prisma/enrichment.json) gồm `additions` (xe mới, có cả đời trước 2006) và `updates` (điền trường còn trống của bản ghi đã có, không ghi đè số liệu sẵn có). Ứng dụng, seed và bộ huấn luyện đều đọc lớp này qua `bundledVehicles()`. Không sửa tay tệp này; tạo lại từ trang thông số đã lưu rồi chạy `npm run train`.
- Tra cứu bằng tên, phiên bản, năm theo thứ tự tùy ý, ví dụ `AB 2019` hoặc `2006 Innova G`. Máy chủ lưu chỉ mục tối đa 5 phút, trả từng nhóm 40 kết quả qua `/api/vehicles`. Nếu không có kết quả trong loại xe hiện tại và chưa lọc hãng hay năm, ứng dụng tìm thêm ở loại xe còn lại. Khi mất kết nối với máy chủ, trang còn danh mục ban đầu. Mức tự nhập cho xe thiếu số liệu được lưu riêng theo ID trên trình duyệt và xóa khi bấm Đặt lại.
- [Đồng bộ giá](lib/sync.ts) lấy bảng hai vùng và mức thay đổi từ [WebGia](https://webgia.tv/xang-dau), so ngày hiệu lực với thông cáo mới nhất trên [Petrolimex](https://www.petrolimex.com.vn/), tính theo giờ ghi trong đường dẫn. Bảng trong thông cáo là ảnh, ứng dụng không xác thực tự động từng con số trên ảnh. Nếu hai kỳ lệch nhau, thông cáo chưa tới giờ hiệu lực, nguồn lỗi hoặc cấu trúc HTML thay đổi, dùng kỳ mới nhất đã có và cảnh báo. PostgreSQL lưu một hàng mỗi ngày hiệu lực, cập nhật cùng ngày thay thế số liệu của ngày đó. API đọc tại `/api/prices`. Khi database không truy cập được, ứng dụng dùng danh mục đi kèm và cảnh báo nếu không lưu được giá. Có thể tự nhập giá, không ghi đè bảng chung.
- [Instrumentation](instrumentation.ts) đồng bộ khi máy chủ khởi động và mỗi 30 phút. Trên hạ tầng không giữ tiến trình liên tục cần cấu hình bộ lập lịch bên ngoài chạy `npm run sync` mỗi 30 phút. Theo dõi điều khoản truy cập, giới hạn tần suất và thay đổi cấu trúc nguồn trước khi vận hành công khai.
- [Danh sách 34 tỉnh thành](https://xaydungchinhsach.chinhphu.vn/bang-danh-muc-va-ma-so-cua-34-tinh-thanh-moi-cac-don-vi-hanh-chinh-cap-xa-moi-11925070418263625.htm) và [phân vùng Petrolimex](https://www.petrolimex.com.vn/ndi/huong-dan-tieu-dung/danh-muc-dia-ban-vung-2-tu-ngay-02-7-2026.html) được khai báo tại `lib/prices.ts`. Tỉnh có cả hai vùng phải chọn theo điểm bán, đảo chọn vùng 2. Giá vùng 2 là mức tham khảo tối đa. Mặc định lần đầu là TP. Hồ Chí Minh, không tự định vị.
- [Bộ tính](lib/calc.ts) ưu tiên mức người dùng nhập, sau đó là định mức nội đô hoặc ngoài đô thị nếu có, cuối cùng là kết hợp. Các hệ số theo loại xe, giao thông, đèo dốc, người và tải, bảo dưỡng, phong cách lái, điều hòa là kịch bản giả định chưa kiểm chứng. Giờ cao điểm gợi ý đông xe một lần. Tỉnh không tác động hệ số tiêu hao. Khứ hồi coi hai chiều như nhau. Tổng tính trên số chưa làm tròn. Chia tiền phân bổ từng đồng dư cho những người đóng góp đầu danh sách.
- Trình duyệt lưu thiết lập và xe gần nhất trong LocalStorage. Địa chỉ tuyến đường, tên nhóm không được ghi vào database. Để xóa tùy chọn, bấm Đặt lại hoặc xóa dữ liệu trang.

## Bản đồ

Điền `VIETMAP_API_KEY` trên máy chủ rồi khởi động lại. Cần quyền Autocomplete v4, Place v4 và Route v4. Xem [luồng tra cứu](https://maps.vietmap.vn/docs/vi/map-api/use-cases/ride-hailing-guide/) và [thông số Route v4](https://maps.vietmap.vn/docs/map-api/route-version/route-v4/). Tra cứu có thể phát sinh phí theo tài khoản. Khi thiếu khóa, xem bản đồ và nhập km thủ công. Định vị yêu cầu người dùng cho phép và HTTPS hoặc localhost. Không đưa khóa vào mã phía trình duyệt.

Ứng dụng dùng Leaflet và nền [OpenStreetMap](https://www.openstreetmap.org/copyright). Kiểm tra [chính sách máy chủ bản đồ](https://operations.osmfoundation.org/policies/tiles/) và quyền hiển thị kết quả VIETMAP trước khi triển khai diện rộng. API máy chủ giới hạn tổng 90 truy vấn/phút mỗi tiến trình. Thiết lập hạn ngạch nhà cung cấp và giới hạn theo người dùng ở cổng mạng khi triển khai công khai.

Chọn gợi ý hoặc chạm bản đồ để đặt từ 2 tới 8 điểm, chọn Tìm đường, xem tuyến và áp dụng km. Hồ sơ xe máy là `motorcycle`, ô tô là `car`. Khi có dữ liệu ùn tắc, đề xuất mức trung bình theo các đoạn có dữ liệu, cho phép sửa. Nếu không có, giữ lựa chọn hiện tại. Chưa kiểm thử trực tiếp với khóa VIETMAP thật.

## Kiểm tra

```sh
npm run lint
npm test
npm run build
npm run test:e2e
```

Kiểm thử trình duyệt cần ứng dụng đang chạy, có bảng giá và Microsoft Edge. Dùng biến `TEST_URL` để đổi URL và `BROWSER_CHANNEL` để chọn trình duyệt Chromium khác. Kiểm thử công thức, phân vùng, định dạng bảng giá và phân tích GeoJSON không yêu cầu khóa API.

Phần dữ liệu và AI kiểm tra riêng, cần container `warehouse` đang chạy:

```powershell
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m pytest
```

[GitHub Actions](.github/workflows/ci.yml) chạy lại tất cả sau mỗi lần đẩy code, trừ kiểm thử trình duyệt và các bài chấm cần mô hình AI.
