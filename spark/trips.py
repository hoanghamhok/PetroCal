"""Các phép biến đổi chuyến taxi, dùng chung cho job batch và job streaming."""

from pyspark.sql import Column, DataFrame
from pyspark.sql import functions as F

COLUMNS = {
    "VendorID": "vendor",
    "tpep_pickup_datetime": "pickup_at",
    "tpep_dropoff_datetime": "dropoff_at",
    "PULocationID": "pickup_zone",
    "DOLocationID": "dropoff_zone",
    "passenger_count": "passengers",
    "trip_distance": "distance_miles",
    "total_amount": "total_amount",
}

# Các cột đủ để nhận ra một chuyến, vì dữ liệu không có mã chuyến.
IDENTITY = ["vendor", "pickup_at", "dropoff_at", "pickup_zone", "dropoff_zone"]
IDENTITY += ["distance_miles", "total_amount"]

MINUTES = "timestampdiff(SECOND, pickup_at, dropoff_at) / 60"

# Chuyến được giữ khi thỏa mọi điều kiện. Tên dùng để đếm số chuyến bị loại vì từng lý do.
RULES = {
    "sai_thang": "date_format(pickup_at, 'yyyy-MM') = month",
    "thoi_luong_ngoai_1_den_180_phut": f"{MINUTES} BETWEEN 1 AND 180",
    "quang_duong_ngoai_0_den_100_dam": "distance_miles > 0 AND distance_miles <= 100",
    "tien_khong_duong": "total_amount > 0",
    # 264 và 265 là "không rõ" và "ngoài thành phố".
    "khu_vuc_khong_ro": "pickup_zone < 264 AND dropoff_zone < 264",
}


def rename(raw: DataFrame) -> DataFrame:
    return raw.select([F.col(old).alias(new) for old, new in COLUMNS.items()])


def passes(rule: str) -> Column:
    """Giá trị null làm điều kiện không xác định, coi như không đạt."""
    return F.coalesce(F.expr(rule), F.lit(False))


def keep_valid(trips: DataFrame) -> DataFrame:
    for rule in RULES.values():
        trips = trips.where(passes(rule))
    return trips


def count_rejected(trips: DataFrame) -> dict[str, int]:
    """Đếm chuyến vi phạm từng điều kiện trong một lần quét. Một chuyến có thể vi phạm nhiều."""
    broken = [F.count_if(~passes(rule)).alias(name) for name, rule in RULES.items()]
    return trips.agg(F.count("*").alias("tong"), *broken).first().asDict()


def merge_repeats(trips: DataFrame) -> DataFrame:
    """Khoảng 0,7% chuyến được nguồn ghi hai lần, bản sau thiếu số khách. Gộp lại thành một."""
    return trips.groupBy("month", *IDENTITY).agg(F.max("passengers").alias("passengers"))


def with_trip_id(trips: DataFrame) -> DataFrame:
    """Băm các cột nhận dạng thành một khóa ngắn, dùng để loại trùng khi chạy streaming."""
    return trips.withColumn("trip_id", F.sha2(F.concat_ws("|", *IDENTITY), 256))


def by_window(trips: DataFrame) -> DataFrame:
    """Số chuyến và doanh thu mỗi 15 phút ở từng khu vực đón, tính theo giờ trả khách."""
    totals = trips.groupBy(F.window("dropoff_at", "15 minutes"), "pickup_zone").agg(
        F.count("*").alias("trips"),
        F.sum(F.col("total_amount").cast("decimal(12,2)")).alias("revenue"),
    )
    # Phải nhóm theo cả window. Nhóm theo window.start thì Spark không biết ô nào đã hết hạn
    # để xóa khỏi bộ nhớ khi chạy streaming.
    start = F.col("window.start").cast("timestamp_ntz").alias("window_start")
    return totals.select(start, "pickup_zone", "trips", "revenue")
