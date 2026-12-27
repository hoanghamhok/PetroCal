# Dự đoán thời gian chuyến đi

Mô hình đoán một chuyến taxi ở New York mất bao nhiêu phút, chỉ từ những gì biết được **trước khi xe chạy**: khu đón, khu trả, giờ, thứ trong tuần và khoảng cách đường thẳng giữa hai khu.

Dữ liệu là 10,8 triệu chuyến mà [job Spark](../spark/README.md) đã làm sạch. Quãng đường thật và tiền cước cũng có sẵn, nhưng chỉ biết khi chuyến đã xong. Đưa chúng vào thì điểm rất đẹp mà lúc dùng thật lại không có, nên không dùng.

## Kết quả

Sai số trung bình (MAE) trên 4,08 triệu chuyến của tháng 10/2026. Không mô hình nào được học từ tháng này. Một nửa số chuyến dài hơn 15,8 phút.

| Cách đoán | Học từ tháng 8 | Học từ tháng 9 |
|---|---|---|
| Trung vị của các chuyến cũ cùng khu đón, khu trả | 5,19 phút | 4,99 phút |
| Hồi quy tuyến tính (scikit-learn) | 5,22 phút | 4,92 phút |
| XGBoost | 4,25 phút | **3,92 phút** |

- **Chia theo thời gian, không trộn ngẫu nhiên.** Học từ tháng 8, chọn tham số bằng tháng 9, thi bằng tháng 10. Nếu trộn, mô hình được xem trước các chuyến cùng ngày, cùng lúc kẹt xe với đề thi.
- **Dữ liệu mới giúp nhiều hơn mô hình to.** Tháng 8 đường vắng, nên mô hình học từ tháng 8 đoán thiếu trung bình 2,3 phút trong tháng 10. Học lại trên tháng 9 giảm sai số 8%, còn tăng độ sâu của cây từ 8 lên 11 chỉ giảm 1,4%. Vì vậy [train.py](train.py) chọn tham số xong thì học lại trên tháng gần nhất rồi mới đưa vào dùng.
- **Chuyến dài khó đoán nhất.** Chuyến dưới 10 phút sai 2,4 phút. Chuyến trên 40 phút sai 11 phút và thường đoán thiếu, vì mô hình không biết tai nạn, mưa hay sự kiện.

## Chạy

Cần dữ liệu từ [job Spark](../spark/README.md) và [bản đồ khu vực](https://d37ci6vzurychx.cloudfront.net/misc/taxi_zones.zip) đặt trong `data/raw/nyc/`.

```powershell
.\.venv\Scripts\python.exe -m ml.train --sample 300000
.\.venv\Scripts\python.exe -m ml.train
.\.venv\Scripts\python.exe -m mlflow ui --backend-store-uri sqlite:///data/mlflow.db
```

Lệnh đầu chạy thử trên 300 nghìn chuyến mỗi tháng, khoảng một phút. Lệnh thứ hai dùng đủ dữ liệu, khoảng sáu phút trên CPU 12 luồng. MLflow giữ tham số và điểm của mọi lần chạy.

[API](../api/README.md) đọc mô hình đang dùng để trả lời `GET /predict`. Có mô hình mới thì API dùng ngay, không cần khởi động lại.

## Học lại mỗi tháng

DAG [retrain_duration](../dags/retrain_duration.py) chạy trong Airflow:

```text
has_new_month ──► drift_report ──► train ──► tốt hơn bản đang dùng ít nhất 1%?
      │                                         ├─ có:    thay
      └─ chưa có tháng mới: dừng                └─ không: giữ bản cũ
```

| Lần chạy thử | Kết quả |
|---|---|
| Theo lịch, chưa có tháng mới | Dừng ngay, không tốn CPU |
| Đang dùng một mô hình yếu, sai 4,31 phút | Thay bằng mô hình mới, sai 3,92 phút |
| Chạy lại ngay sau đó | Giữ bản cũ vì bản mới không tốt hơn |

## Theo dõi dữ liệu thay đổi

`python -m ml.drift` so dữ liệu mới với dữ liệu mô hình đã học. Với một mô hình học từ tháng 8:

| | Tháng 8 | Tháng 9 | Tháng 10 |
|---|---|---|---|
| Trung vị thời gian chuyến đi | 14,3 phút | 15,5 phút | 15,8 phút |
| Sai số của mô hình | 3,4 phút | 4,4 phút | 4,3 phút |
| Đoán lệch | −0,5 phút | −2,2 phút | −2,3 phút |

PSI là thước đo quen dùng để so hai phân bố, dưới 0,1 được coi là ổn định. Ở đây mọi đặc trưng đều dưới 0,03, vậy mà mô hình đã kém đi rõ rệt: khách vẫn đi từ những khu đó, vào những giờ đó, nhưng cùng một tuyến thì đi lâu hơn. Chỉ nhìn phân bố thì bỏ sót, nên báo cáo có cả sai số từng tháng.

## Giới hạn

- Chỉ có ba tháng dữ liệu. Cách học lại trên tháng gần nhất được chọn sau khi đã xem kết quả của tháng 10, nên cần thêm một tháng mới để kiểm chứng.
- Trung bình tốt hơn không có nghĩa là tuyến nào cũng tốt hơn. Từ Midtown đi sân bay JFK lúc tan tầm, mô hình đang dùng sai 11,2 phút, còn mô hình học từ tháng 8 chỉ sai 8,1 phút.
- Khoảng cách là đường thẳng giữa hai khu, không phải đường đi thật.
- Đây là taxi New York, không áp dụng được cho Việt Nam.
