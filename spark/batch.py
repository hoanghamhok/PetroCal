"""Job batch: làm sạch chuyến taxi NYC, thêm tên quận, ghi Parquet chia theo tháng.

docker compose run --rm spark spark/batch.py                 cách đang dùng
docker compose run --rm spark spark/batch.py --join merge    cách cũ, để so sánh
docker compose run --rm spark spark/batch.py --month 2026-10 chỉ một tháng
"""

import argparse
import json
import time
import urllib.request
from pathlib import Path

from pyspark.sql import DataFrame, Observation, SparkSession
from pyspark.sql import functions as F

from spark.trips import MINUTES, count_rejected, keep_valid, merge_repeats, rename

DATA = Path("data")


def read_months(spark: SparkSession, month: str) -> DataFrame:
    """Mỗi file là một tháng. Tháng lấy từ tên file để phát hiện chuyến ghi sai ngày."""
    raw = spark.read.parquet(f"{DATA}/raw/nyc/yellow_tripdata_{month}.parquet")
    month = F.regexp_extract(F.input_file_name(), r"tripdata_(\d{4}-\d{2})", 1)
    return rename(raw).withColumn("month", month)


def add_boroughs(trips: DataFrame, zones: DataFrame, join: str) -> DataFrame:
    """Bảng khu vực chỉ có 265 dòng. Gửi nó tới mọi executor thì không phải shuffle chuyến đi."""
    for side in ("pickup", "dropoff"):
        names = zones.select(
            F.col("LocationID").alias(f"{side}_zone"), F.col("Borough").alias(f"{side}_borough")
        )
        trips = trips.join(names.hint(join), f"{side}_zone")
    return trips


def stage_metrics(spark: SparkSession) -> dict[str, float]:
    """Cộng số liệu của các stage từ API mà Spark UI dùng."""
    url = f"{spark.sparkContext.uiWebUrl}/api/v1/applications/{spark.sparkContext.applicationId}"
    with urllib.request.urlopen(f"{url}/stages?status=complete") as res:
        stages = json.load(res)
    total = {k: sum(s[k] for s in stages) for k in ("shuffleWriteBytes", "diskBytesSpilled")}
    return {
        "shuffle_mb": round(total["shuffleWriteBytes"] / 1e6, 1),
        "spill_mb": round(total["diskBytesSpilled"] / 1e6, 1),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--join", choices=["broadcast", "merge"], default="broadcast")
    parser.add_argument("--month", default="*", help="ví dụ 2026-10, bỏ trống để chạy mọi tháng")
    parser.add_argument("--out", default=f"{DATA}/lake/trips")
    args = parser.parse_args()

    spark = SparkSession.builder.appName(f"trips-{args.join}").getOrCreate()
    spark.sparkContext.setLogLevel("WARN")
    # Mỗi task đọc ít hơn thì bước gộp chuyến trùng vừa bộ nhớ, không tràn 264 MB ra đĩa.
    spark.conf.set("spark.sql.files.maxPartitionBytes", "32m")
    trips = read_months(spark, args.month)
    zones = spark.read.csv(f"{DATA}/raw/nyc/taxi_zone_lookup.csv", header=True, inferSchema=True)
    rejected = count_rejected(trips)

    result = add_boroughs(merge_repeats(keep_valid(trips)), zones, args.join)
    result = result.withColumn("minutes", F.round(F.expr(MINUTES), 2))
    result.explain()
    # Đếm số dòng ngay lúc ghi, không phải đọc lại kết quả.
    written = Observation()
    result = result.observe(written, F.count("*").alias("rows"))
    before = stage_metrics(spark)
    started = time.perf_counter()
    # Chỉ ghi đè các tháng có trong lần chạy này, nên chạy lại không sinh dữ liệu trùng.
    spark.conf.set("spark.sql.sources.partitionOverwriteMode", "dynamic")
    # Mặc định Spark sắp xếp theo tháng để mỗi task chỉ mở một file một lúc, làm tràn 340 MB ra đĩa.
    # Mỗi task chỉ gặp vài tháng nên mở vài file cùng lúc là đủ, không cần sắp xếp.
    spark.conf.set("spark.sql.maxConcurrentOutputFileWriters", 4)
    result.write.mode("overwrite").partitionBy("month").parquet(args.out)
    seconds = time.perf_counter() - started
    after = stage_metrics(spark)

    report = {
        "join": args.join,
        "thang": args.month,
        "giay": round(seconds, 1),
        **{k: round(after[k] - before[k], 1) for k in after},
        "so_dong_vao": rejected.pop("tong"),
        "so_dong_ra": written.get["rows"],
        "bi_loai": rejected,
    }
    print("KET_QUA", json.dumps(report, ensure_ascii=False))
    spark.stop()


if __name__ == "__main__":
    main()
