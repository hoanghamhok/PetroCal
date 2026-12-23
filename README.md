# PetroCal

Ứng dụng tiếng Việt để tính chi phí đi xe, suy ra số km từ ngân sách và chia tiền. Dùng Next.js App Router, TypeScript, Tailwind CSS, thành phần Button theo shadcn/ui, Radix Dialog, Lucide, React Hook Form, Zod, Prisma và PostgreSQL. Font Be Vietnam Pro được phục vụ cục bộ.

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

Cụm PostgreSQL 18 riêng nằm ở `.pg`, chỉ lắng nghe trên 127.0.0.1 cổng 55438. Mật khẩu đã tạo riêng nằm trong `.env`. Không cần chạy Docker song song. Sau khi khởi động lại máy, nếu cụm chưa chạy, mở PowerShell trong thư mục dự án và chạy

```powershell
& 'C:\Program Files\PostgreSQL\18\bin\pg_ctl.exe' -D .pg -l .tmp/postgres.log -o "-p 55438 -h 127.0.0.1" start
npm.cmd run dev
```

Dừng cụm này bằng `pg_ctl.exe -D .pg stop` từ cùng thư mục với đường dẫn thực thi như trên. Thư mục `.pg` và `.tmp` chỉ có ở máy đã cấu hình, không nằm trong mã nguồn.

## Dữ liệu và giới hạn

- [Danh mục ban đầu](prisma/vehicles.json) gồm 52 xe máy và 44 ô tô của 14 hãng, gồm một số đời cũ. Đây là danh mục chọn lọc. Mỗi bản ghi có liên kết và ngày tra cứu. Nguồn gồm [Honda](https://www.honda.com.vn/xe-may/san-pham/vision?changeVersionFlag=2025), [Yamaha](https://yamaha-motor.com.vn/xe/xe-tay-ga/), [Toyota](https://www.toyota.com.vn/tin-tuc/thong-tin-bo-tro/xe-toyota-45596), [SYM](https://www.sym.com.vn/san-pham/elite-50-17.html), Piaggio, [VnExpress V-Car](https://vnexpress.net/oto-xe-may/v-car) và Medicar. Số liệu nguồn thứ cấp cần đối chiếu với nhãn xe. Trường trống là chưa xác minh. Đời xe là năm phiên bản khi nguồn có ghi. Loại xăng/dầu chỉ phân nhóm, không xác nhận tương thích ethanol hoặc trị số RON cho từng đời. Kiểm tra sổ tay xe. Sửa JSON rồi chạy `npm run seed` để cập nhật. Seed giữ các ID đã có và không xóa bản ghi cũ.
- [Danh mục mở rộng](prisma/catalog.json) có các năm từ 2006 đến 2026, chưa bao quát mọi phiên bản lưu hành. Mỗi mục ghi đường dẫn nguồn trong `source`. Các mã `bb-`, `vb-`, `vc-` lấy thông số từng phiên bản từ [Bonbanh](https://bonbanh.com/thong-so-ky-thuat-xe-toyota-innova-nam-2006), [V-Bike](https://vnexpress.net/oto-xe-may/v-bike/dong-xe/honda-vision-16) và [V-Car](https://vnexpress.net/oto-xe-may/v-car). Với `vr-`, năm là năm công bố của [Cục Đăng kiểm Việt Nam](https://www.vr.org.vn/Pages/thong-bao.aspx?ItemID=2229). Với `dk-` năm đăng ký lấy từ tin xe máy. Với `ad-` năm theo tin rao. Các năm này có thể khác năm sản xuất. Hai nhóm tin rao chỉ bổ sung dữ liệu nhận dạng, có thể có sai sót và cần người dùng nhập L/100 km. Các xe có thông số cũng cần kiểm tra với nhãn xe thực tế.
- Tra cứu bằng tên, phiên bản, năm theo thứ tự tùy ý, ví dụ `AB 2019` hoặc `2006 Innova G`. Máy chủ lưu chỉ mục tối đa 5 phút, trả từng nhóm 40 kết quả qua `/api/vehicles`. Nếu không có kết quả trong loại xe hiện tại và chưa lọc hãng hay năm, ứng dụng tìm thêm ở loại xe còn lại. Khi mất kết nối với máy chủ, trang còn danh mục ban đầu. Mức tự nhập cho xe thiếu số liệu được lưu riêng theo ID trên trình duyệt và xóa khi bấm Đặt lại.
- [Đồng bộ giá](lib/sync.ts) lấy bảng hai vùng và mức thay đổi từ [WebGia](https://webgia.tv/xang-dau), kiểm tra ngày hiệu lực với đường dẫn thông cáo mới trên [Petrolimex](https://www.petrolimex.com.vn/). Bảng trong thông cáo là ảnh, ứng dụng không xác thực tự động từng con số trên ảnh. Nếu hai kỳ lệch nhau, nguồn lỗi hoặc cấu trúc HTML thay đổi, dùng kỳ đã lưu và cảnh báo. PostgreSQL lưu một hàng mỗi ngày hiệu lực, cập nhật cùng ngày thay thế số liệu của ngày đó. API đọc tại `/api/prices`. Khi database không truy cập được, ứng dụng dùng danh mục đi kèm và cảnh báo nếu không lưu được giá. Có thể tự nhập giá, không ghi đè bảng chung.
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
