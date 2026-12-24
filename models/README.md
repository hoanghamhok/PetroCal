# Mức tiêu hao tham khảo theo dung tích

Mục tiêu của mô hình là mức **kết hợp trong danh mục** (L/100 km). Mức này có thể khác mức tiêu hao một chiếc xe đang sử dụng. Dữ liệu chưa có lịch sử bảo dưỡng, hao mòn, quãng đường tích lũy hay mức thực đo có thể đối chiếu cho các đời cũ. Không học hệ số lão hóa từ năm đăng ký, năm tin đăng hay năm công bố.

## Cập nhật

1. Bổ sung dữ liệu gốc vào `prisma/vehicles.json` hoặc `prisma/catalog.json` kèm mã định danh, nguồn, ngày kiểm tra và đơn vị đúng. Không dùng kết quả dự đoán làm nhãn. Cập nhật danh sách nguồn và khoảng năm hợp lệ trong `scripts/train.ts` sau khi rà soát nguồn mới.
2. Chạy `npm run train` từ thư mục gốc. Lệnh chỉ đọc hai tệp trên và ghi `models/engine.json` cùng `models/evaluation.json`. Không cần kết nối PostgreSQL. Không đưa nhật ký đổ xăng cá nhân vào tập này.
3. Xem số lượng loại trừ, các dòng sai số cao và độ phủ theo nhóm. So sánh trên cùng tập kiểm thử. Nếu thay đổi cách gom dòng, cần kiểm tra lại các tên tương đương trước khi so sánh.
4. Chạy `npm run train:check`, `npm test`, `npm run lint`, `npm run build` và kiểm thử trình duyệt với `npm run test:e2e` khi máy chủ đang chạy. Khi thay đổi dữ liệu danh mục, cập nhật PostgreSQL riêng bằng `npm run seed`.

## Chuẩn bị dữ liệu

- Kiểm tra ID trùng, tên, loại, nhiên liệu, năm, nguồn HTTPS, mức kết hợp và dung tích. Giữ nguyên dữ liệu gốc. Loại bản ghi năm 0 khỏi chỉ mục tra cứu và tập học. `reasons` ghi lý do đầu tiên của mỗi dòng bị loại. Dòng thiếu năm vẫn có thể dùng nếu có cc và mức kết hợp. Không dùng năm làm đặc trưng.
- Tách xe máy xăng, ô tô xăng và ô tô diesel. Bỏ phiên bản nhận diện được là hybrid theo tên hoặc mã. Tên gọi có thể mơ hồ. Hiện chưa cung cấp gợi ý cho xe hai thì, xe thay động cơ hoặc hybrid. Người dùng cần kiểm tra loại động cơ vì danh mục thiếu trường này.
- Chuẩn hóa tên một số họ xe, làm tròn cc đến đơn vị, lấy trung vị các mức kết hợp khác nhau cho mỗi họ và dung tích. Bước này giảm ảnh hưởng của màu, phiên bản và mức sao chép giữa các năm. Một điểm gộp có thể gồm nhiều thế hệ và hộp số.

## Huấn luyện và đánh giá

Mỗi loại xe có một mô hình. Thành phần thứ nhất là hồi quy tuyến tính trên log dung tích và log mức tiêu hao. Mỗi họ có tổng trọng số ban đầu bằng nhau. Dùng 25 vòng bình phương tối thiểu có trọng số, giảm ảnh hưởng của phần dư log lớn hơn 0,15. Thành phần thứ hai lấy trung vị của tối đa 5 họ xe gần dung tích nhất, bao gồm mọi họ đồng hạng ở ngưỡng thứ 5, trong khoảng ±20%. Mỗi họ có một phiếu.

Kiểm thử chéo 5 phần theo họ xe. Những mẫu cùng họ luôn nằm cùng phần. Bên trong từng tập học, kiểm thử chéo 4 phần để chọn trọng số thành phần thứ hai trong 0%, 50%, 100% theo sai số tuyệt đối trung bình (MAE). Mỗi họ có trọng số ngang nhau. Khi xuất bản, chọn lại trọng số trên toàn bộ tập hợp lệ. Các hệ số ở tệp xuất có thể khác từng lần kiểm thử.

Chỉ dự đoán trong miền dung tích có mẫu và có ít nhất 4 họ khác nhau trong ±20%. Một nhóm cần ít nhất 30 họ để huấn luyện, có dự đoán kiểm thử cho ít nhất 25 họ và ít nhất 50% điểm gộp, MAE thấp hơn trung vị chung của tập học. Đây là ngưỡng vận hành, chưa được kiểm chứng ngoài thực địa.

Trong báo cáo, `coverage` là tỷ lệ **điểm gộp đủ đầu vào** nhận được dự đoán ngoài tập học. `mae`, `baseline`, `trendMAE` và `nearestMAE` so sánh cùng các điểm này. Trung vị chung lấy trên trung vị từng họ trong phần học. MAE được tính trong từng họ rồi lấy trung bình giữa các họ. `years2006to2018` tính riêng theo hàng dữ liệu có năm phiên bản 2006–2018 trong các họ kiểm thử, không bao gồm năm đăng ký hay công bố. Không có mẫu kiểm thử xe máy cũ trong nhóm này.

Khoảng tham khảo lấy giá trị trung tâm nhân và chia cho exp(phân vị 80% của sai số log tuyệt đối ngoài tập học trên các điểm gộp). Kết quả chi phí và tầm đi cũng dùng hệ số này. Đây là mô tả sai số đã quan sát, không phải khoảng bảo đảm cho xe cụ thể. Chưa lượng hóa sai số từ điều kiện giao thông, giá, quãng đường và tình trạng kỹ thuật.

Nguồn sai số còn lại gồm tên họ xe chưa đồng nhất, dữ liệu thứ cấp, thiếu mẫu cho một số dung tích và khác biệt giữa hai xe cùng cc. Để đo độ chính xác ngoài thực địa cần tập số đo đầy bình độc lập có sự đồng ý của chủ xe, tách tập theo chiếc xe và thời gian, kiểm tra theo đời, công nghệ động cơ và điều kiện chạy trước khi hiệu chỉnh.
