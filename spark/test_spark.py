"""Chạy trong image Spark:

docker compose run --rm --no-deps --entrypoint pytest spark -p no:cacheprovider spark/test_spark.py
"""

import pytest
from pyspark.sql import SparkSession

from spark.trips import count_rejected, keep_valid, with_trip_id

SCHEMA = """vendor int, pickup_at timestamp, dropoff_at timestamp, pickup_zone int,
            dropoff_zone int, distance_miles double, total_amount double"""


@pytest.fixture(scope="module")
def spark():
    session = SparkSession.builder.master("local[2]").getOrCreate()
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


def test_trip_id_depends_on_every_main_column(spark):
    rows = [trip(), trip(), trip(total=31.0), trip(zone=133)]
    ids = [row.trip_id for row in with_trip_id(frame(spark, rows)).collect()]
    assert ids[0] == ids[1] and len(set(ids)) == 3
