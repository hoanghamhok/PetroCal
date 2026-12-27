"""So kết quả streaming trong PostgreSQL với cách tính batch trên cùng một ngày dữ liệu."""

import argparse
import json
import sys

from pyspark.sql import SparkSession

from pipelines.config import connect
from spark.replay import trips_of
from spark.trips import by_window


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--day", default="2026-10-15")
    args = parser.parse_args()

    spark = SparkSession.builder.appName("compare").getOrCreate()
    spark.sparkContext.setLogLevel("WARN")
    unique = trips_of(spark, args.day).dropDuplicates(["trip_id"])
    batch = {(r[0], r[1]): (r[2], r[3]) for r in by_window(unique).collect()}
    spark.stop()
    with connect() as conn:
        rows = conn.execute("SELECT window_start, pickup_zone, trips, revenue FROM raw.trip_window")
        stream = {(r[0], r[1]): (r[2], r[3]) for r in rows}

    different = [k for k in batch.keys() | stream.keys() if batch.get(k) != stream.get(k)]
    report = {
        "chuyen_batch": sum(v[0] for v in batch.values()),
        "chuyen_streaming": sum(v[0] for v in stream.values()),
        "so_o": len(batch),
        "o_khac_nhau": len(different),
    }
    print("KET_QUA", json.dumps(report))
    sys.exit(1 if different else 0)


if __name__ == "__main__":
    main()
