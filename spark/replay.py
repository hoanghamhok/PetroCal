"""Phát lại các chuyến của một ngày như thể chúng đang xảy ra. Đây là luồng MÔ PHỎNG từ dữ liệu cũ.

docker compose run --rm spark spark/replay.py --to files
docker compose run --rm spark spark/replay.py --to kafka

Giống nguồn thật, khoảng 2% sự kiện bị gửi hai lần và 5% đến muộn tới 20 phút.
"""

import argparse
import itertools
import json
import os
import time
from collections.abc import Iterable, Iterator
from pathlib import Path

from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F

from spark.trips import IDENTITY, with_trip_id


def trips_of(spark: SparkSession, day: str) -> DataFrame:
    trips = spark.read.parquet("data/lake/trips").where(F.col("month") == day[:7])
    return with_trip_id(trips.where(F.to_date("dropoff_at") == day))


def events(trips: DataFrame) -> DataFrame:
    """Sắp theo giờ gửi. Dùng hash thay cho số ngẫu nhiên nên lần nào chạy cũng như nhau."""
    late = F.when(F.crc32("trip_id") % 20 == 0, F.expr("make_dt_interval(0, 0, 20)"))
    sent = trips.withColumn(
        "sent_at", F.col("dropoff_at") + F.coalesce(late, F.expr("make_dt_interval()"))
    )
    twice = sent.where(F.crc32("trip_id") % 50 == 1)
    payload = F.to_json(F.struct(*IDENTITY), {"timestampNTZFormat": "yyyy-MM-dd HH:mm:ss"})
    return sent.unionAll(twice).orderBy("sent_at").select("pickup_zone", payload.alias("value"))


def chunks(rows: Iterable, size: int) -> Iterator[list]:
    rows = iter(rows)
    while chunk := list(itertools.islice(rows, size)):
        yield chunk


def to_files(rows, folder: Path, size: int, pause: float) -> int:
    folder.mkdir(parents=True, exist_ok=True)
    sent = 0
    for number, chunk in enumerate(chunks(rows, size)):
        # Spark bỏ qua file bắt đầu bằng dấu chấm, nên không bao giờ đọc phải file đang ghi dở.
        temp = folder / f".{number:05}.json"
        temp.write_text("\n".join(row.value for row in chunk), "utf-8")
        temp.rename(folder / f"{number:05}.json")
        sent += len(chunk)
        time.sleep(pause)
    return sent


def to_kafka(rows, topic: str, size: int, pause: float) -> int:
    from confluent_kafka import Producer
    from confluent_kafka.admin import AdminClient, NewTopic

    servers = {"bootstrap.servers": os.environ["KAFKA_SERVERS"]}
    # Phải giữ biến này tới khi tạo xong, nếu không Python dọn nó đi và kết nối bị đóng.
    admin = AdminClient(servers)
    for future in admin.create_topics([NewTopic(topic, 3, 1)]).values():
        try:
            future.result()
        except Exception as error:
            if "TOPIC_ALREADY_EXISTS" not in str(error):
                raise
    # acks=all và idempotence: gửi lại khi mạng lỗi không tạo thêm bản sao trong Kafka.
    producer = Producer(servers | {"enable.idempotence": True, "linger.ms": 50})
    failed, sent = [], 0
    for chunk in chunks(rows, size):
        for row in chunk:
            # Khóa là khu vực đón: các chuyến cùng khu vực vào cùng partition nên giữ đúng thứ tự.
            producer.produce(
                topic,
                key=str(row.pickup_zone),
                value=row.value,
                on_delivery=lambda error, _: failed.append(error) if error else None,
            )
            producer.poll(0)
        sent += len(chunk)
        producer.flush()
        time.sleep(pause)
    if failed:
        raise RuntimeError(f"{len(failed)} sự kiện không gửi được: {failed[0]}")
    return sent


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--to", choices=["files", "kafka"], required=True)
    parser.add_argument("--day", default="2026-10-15")
    parser.add_argument("--size", type=int, default=2000, help="số sự kiện mỗi đợt")
    parser.add_argument("--pause", type=float, default=0.5, help="số giây nghỉ giữa hai đợt")
    args = parser.parse_args()

    spark = SparkSession.builder.appName("replay").getOrCreate()
    spark.sparkContext.setLogLevel("WARN")
    rows = events(trips_of(spark, args.day)).toLocalIterator()
    if args.to == "files":
        sent = to_files(rows, Path("data/stream/in"), args.size, args.pause)
    else:
        sent = to_kafka(rows, "trips", args.size, args.pause)
    print("KET_QUA", json.dumps({"da_gui": sent, "toi": args.to}))
    spark.stop()


if __name__ == "__main__":
    main()
