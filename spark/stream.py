"""Job streaming: đếm chuyến và doanh thu mỗi 15 phút theo khu vực, ghi vào PostgreSQL.

docker compose run --rm spark spark/stream.py --source files           chạy liên tục
docker compose run --rm spark spark/stream.py --source kafka --drain   xử lý hết rồi dừng

Tắt đột ngột rồi bật lại thì kết quả vẫn đúng: checkpoint nhớ đã đọc tới đâu, còn batch bị làm lại
chỉ ghi đè đúng các dòng cũ.
"""

import argparse
import json
import os
from pathlib import Path

from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F

from pipelines.config import connect
from spark.trips import by_window, with_trip_id

# Watermark chỉ nhận kiểu timestamp có múi giờ. Dữ liệu là giờ New York không ghi múi giờ, nên coi
# như UTC: giá trị giữ nguyên và không bị nhảy khi đổi giờ mùa hè.
TIMEZONE = {"spark.sql.session.timeZone": "UTC"}
INBOX = Path("data/stream/in")
SCHEMA = """vendor int, pickup_at timestamp, dropoff_at timestamp, pickup_zone int,
            dropoff_zone int, distance_miles double, total_amount double"""

# Sự kiện muộn hơn mức này so với sự kiện mới nhất đã thấy sẽ bị bỏ, đổi lại Spark được xóa bớt
# trạng thái cũ thay vì giữ mãi.
WATERMARK = "30 minutes"


def read(spark: SparkSession, source: str) -> DataFrame:
    options = {"timestampFormat": "yyyy-MM-dd HH:mm:ss"}
    if source == "files":
        # Spark báo lỗi nếu thư mục chưa có, dù file có thể đến sau.
        INBOX.mkdir(parents=True, exist_ok=True)
        stream = spark.readStream.schema(SCHEMA).options(**options)
        return stream.option("maxFilesPerTrigger", 5).json(str(INBOX))
    messages = (
        spark.readStream.format("kafka")
        .option("kafka.bootstrap.servers", os.environ["KAFKA_SERVERS"])
        .option("subscribe", "trips")
        .option("startingOffsets", "earliest")
        .option("maxOffsetsPerTrigger", 10_000)
        .load()
    )
    value = F.from_json(F.col("value").cast("string"), SCHEMA, options)
    return messages.select(value.alias("trip")).select("trip.*")


def transform(events: DataFrame) -> DataFrame:
    unique = (
        with_trip_id(events)
        .withWatermark("dropoff_at", WATERMARK)
        .dropDuplicatesWithinWatermark(["trip_id"])
    )
    return by_window(unique)


def save(batch: DataFrame, batch_id: int) -> None:
    """Ghi đè theo khóa trong một transaction, nên một batch chạy lại không làm sai số liệu."""
    rows = [tuple(row) for row in batch.collect()]
    with connect() as conn, conn.cursor() as cur:
        cur.executemany(
            """INSERT INTO raw.trip_window (window_start, pickup_zone, trips, revenue)
               VALUES (%s, %s, %s, %s)
               ON CONFLICT (window_start, pickup_zone)
               DO UPDATE SET trips = EXCLUDED.trips, revenue = EXCLUDED.revenue""",
            rows,
        )
    print("BATCH", json.dumps({"batch": batch_id, "dong_cap_nhat": len(rows)}), flush=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", choices=["files", "kafka"], required=True)
    parser.add_argument("--drain", action="store_true", help="xử lý hết dữ liệu đang có rồi dừng")
    args = parser.parse_args()

    spark = SparkSession.builder.appName(f"stream-{args.source}").config(map=TIMEZONE).getOrCreate()
    spark.sparkContext.setLogLevel("WARN")
    # Mặc định 200 partition là quá nhiều cho một máy và một ngày dữ liệu.
    spark.conf.set("spark.sql.shuffle.partitions", 4)
    trigger = {"availableNow": True} if args.drain else {"processingTime": "2 seconds"}
    query = (
        transform(read(spark, args.source))
        .writeStream.outputMode("update")
        .option("checkpointLocation", f"data/stream/checkpoint-{args.source}")
        .foreachBatch(save)
        .trigger(**trigger)
        .start()
    )
    query.awaitTermination()


if __name__ == "__main__":
    main()
