"""Chạy trong image Spark:

docker compose run --rm --no-deps --entrypoint pytest spark -p no:cacheprovider spark/test_spark.py
"""

import pytest
from pyspark.sql import SparkSession

from spark.stream import SCHEMA, TIMEZONE, transform
from spark.trips import count_rejected, keep_valid, merge_repeats, with_trip_id


@pytest.fixture(scope="module")
def spark():
    session = SparkSession.builder.master("local[2]").config(map=TIMEZONE).getOrCreate()
    session.conf.set("spark.sql.shuffle.partitions", 2)
    yield session
    session.stop()


def trip(pickup="2026-10-15 08:00:00", dropoff="2026-10-15 08:20:00", zone=132, total=30.0, **more):
    values = {
        **{"vendor": 1, "pickup_at": pickup, "dropoff_at": dropoff, "pickup_zone": zone},
        **{"dropoff_zone": 161, "distance_miles": 5.0, "total_amount": total, "month": "2026-10"},
    }
    return values | more


def frame(spark, rows):
    text = spark.createDataFrame(rows, "month string, " + SCHEMA.replace("timestamp", "string"))
    casts = {c: text[c].cast("timestamp_ntz") for c in ("pickup_at", "dropoff_at")}
    return text.withColumns(casts)


def test_only_valid_trips_are_kept(spark):
    rows = [
        trip(),
        trip(pickup="2026-09-30 23:50:00", dropoff="2026-10-01 00:10:00"),
        trip(dropoff="2026-10-15 08:00:20"),
        trip(total=-30.0),
        trip(distance_miles=None),
        trip(zone=264, total=0.0),
    ]
    trips = frame(spark, rows)
    assert keep_valid(trips).count() == 1
    rejected = count_rejected(trips)
    assert rejected.pop("tong") == 6
    # Chuyến cuối sai hai điều kiện nên được đếm ở cả hai.
    assert list(rejected.values()) == [1, 1, 1, 2, 1]


def test_trip_recorded_twice_is_merged(spark):
    schema = "month string, passengers long, " + SCHEMA.replace("timestamp", "string")
    rows = [trip(passengers=2), trip(passengers=None), trip(passengers=1, total=31.0)]
    merged = merge_repeats(spark.createDataFrame(rows, schema)).orderBy("total_amount").collect()
    # Giữ lại bản có số khách.
    assert [(row.total_amount, row.passengers) for row in merged] == [(30.0, 2), (31.0, 1)]


def test_trip_id_depends_on_every_main_column(spark):
    rows = [trip(), trip(), trip(total=31.0), trip(zone=133)]
    ids = [row.trip_id for row in with_trip_id(frame(spark, rows)).collect()]
    assert ids[0] == ids[1] and len(set(ids)) == 3


def test_stream_ignores_duplicates_and_very_late_events(spark, tmp_path):
    folder, state = tmp_path / "in", tmp_path / "checkpoint"
    folder.mkdir()
    results = {}

    def keep(batch, _):
        results.update({(str(r.window_start), r.pickup_zone): r.trips for r in batch.collect()})

    def send(name, *rows):
        lines = frame(spark, rows).drop("month").toJSON().collect()
        (folder / name).write_text("\n".join(lines), "utf-8")
        events = spark.readStream.schema(SCHEMA).json(str(folder))
        writer = transform(events).writeStream.outputMode("update").foreachBatch(keep)
        # Mỗi lần gửi là một query mới dùng lại checkpoint, như khi job bị tắt rồi bật lại.
        writer = writer.option("checkpointLocation", str(state)).trigger(availableNow=True)
        query = writer.start()
        query.awaitTermination()
        return {
            op["operatorName"]: op["numRowsTotal"] for op in query.lastProgress["stateOperators"]
        }

    send("1.json", trip(), trip(), trip(total=31.0))
    assert results == {("2026-10-15 08:15:00", 132): 2}
    # Gửi lặp sau khi khởi động lại vẫn bị nhận ra. Chuyến muộn 10 phút được cộng vào cửa sổ cũ.
    send("2.json", trip(), trip(total=32.0), trip(dropoff="2026-10-15 08:29:00", total=33.0))
    assert results == {("2026-10-15 08:15:00", 132): 4}
    # Sự kiện lúc 10:00 đẩy watermark tới 9:30, nên chuyến lúc 8:20 đến sau đó bị bỏ.
    send("3.json", trip(dropoff="2026-10-15 10:00:00", total=34.0))
    remembered = send("4.json", trip(total=35.0))
    assert results[("2026-10-15 08:15:00", 132)] == 4
    # Spark đã quên mọi thứ trước 9:30, chỉ còn nhớ chuyến lúc 10:00.
    assert set(remembered.values()) == {1}
