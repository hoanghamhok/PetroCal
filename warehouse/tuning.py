"""Đo hiệu quả của index trên một tháng chuyến taxi.

python -m warehouse.tuning

Nạp tháng 10/2026 vào raw.trip, chạy từng câu truy vấn trước và sau khi thêm index bằng
EXPLAIN (ANALYZE, BUFFERS), rồi in bảng so sánh. Mỗi câu chạy 5 lần, lấy trung vị.
"""

import io
import statistics

import psycopg
import pyarrow.dataset as ds
from pyarrow import csv

from pipelines.config import ROOT, connect
from pipelines.load import prepare

COLUMNS = ["pickup_at", "dropoff_at", "pickup_zone", "dropoff_zone", "passengers"]
COLUMNS += ["distance_miles", "total_amount", "minutes"]

# Tên, câu truy vấn, index được thêm
CASES = [
    (
        "Một khu vực trong một ngày",
        """SELECT count(*), avg(total_amount) FROM raw.trip
           WHERE pickup_zone = 132 AND pickup_at >= '2026-10-15' AND pickup_at < '2026-10-16'""",
        "CREATE INDEX trip_zone_time ON raw.trip (pickup_zone, pickup_at)",
    ),
    (
        "Thời gian trung vị của một tuyến",
        """SELECT percentile_cont(0.5) WITHIN GROUP (ORDER BY minutes) FROM raw.trip
           WHERE pickup_zone = 237 AND dropoff_zone = 236""",
        """CREATE INDEX trip_route ON raw.trip (pickup_zone, dropoff_zone) INCLUDE (minutes)""",
    ),
    (
        "Bọc cột trong hàm: date(pickup_at) = ...",
        "SELECT count(*) FROM raw.trip WHERE date(pickup_at) = '2026-10-15'",
        "CREATE INDEX trip_time ON raw.trip (pickup_at)",
    ),
    (
        "Cùng điều kiện, viết thành khoảng",
        """SELECT count(*) FROM raw.trip
           WHERE pickup_at >= '2026-10-15' AND pickup_at < '2026-10-16'""",
        None,
    ),
    (
        "Điều kiện lấy phần lớn bảng: passengers = 1",
        "SELECT avg(total_amount) FROM raw.trip WHERE passengers = 1",
        "CREATE INDEX trip_passengers ON raw.trip (passengers)",
    ),
]


def load(conn: psycopg.Connection) -> int:
    trips = ds.dataset(ROOT / "data/lake/trips", partitioning="hive")
    batches = trips.to_batches(columns=COLUMNS, filter=ds.field("month") == "2026-10")
    with conn.transaction(), conn.cursor() as cur:
        cur.execute("DROP INDEX IF EXISTS raw.trip_zone_time, raw.trip_route")
        cur.execute("DROP INDEX IF EXISTS raw.trip_time, raw.trip_passengers")
        cur.execute("TRUNCATE raw.trip")
        with cur.copy(f"COPY raw.trip ({', '.join(COLUMNS)}) FROM STDIN (FORMAT csv)") as copy:
            for batch in batches:
                text = io.BytesIO()
                csv.write_csv(batch, text, csv.WriteOptions(include_header=False))
                copy.write(text.getvalue())
    # Cập nhật thống kê cho planner và visibility map cho index only scan.
    conn.commit()
    conn.autocommit = True
    conn.execute("VACUUM ANALYZE raw.trip")
    return conn.execute("SELECT count(*) FROM raw.trip").fetchone()[0]


def scan(plan: dict) -> str:
    """Tên cách đọc bảng, là nút lá của kế hoạch thực thi."""
    while "Plans" in plan:
        plan = plan["Plans"][0]
    return plan["Node Type"]


def measure(conn: psycopg.Connection, query: str) -> tuple[str, float, int]:
    plans = [
        conn.execute(f"EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) {query}").fetchone()[0][0]
        for _ in range(5)
    ]
    plan = plans[-1]["Plan"]
    pages = plan["Shared Hit Blocks"] + plan["Shared Read Blocks"]
    return scan(plan), statistics.median(p["Execution Time"] for p in plans), pages


def main() -> None:
    with connect() as conn:
        prepare(conn)
        print(f"{load(conn):,} dòng")
        print("| Truy vấn | Trước | Sau | Số trang đọc (8 KB) |\n|---|---|---|---|")
        for name, query, index in CASES:
            before = measure(conn, query) if index else None
            if index:
                conn.execute(index)
                conn.execute("VACUUM ANALYZE raw.trip")
            after = measure(conn, query)
            first = f"{before[1]:.1f} ms, {before[0]}" if before else "như trên"
            pages = f"{before[2]:,} → {after[2]:,}" if before else f"{after[2]:,}"
            print(f"| {name} | {first} | {after[1]:.1f} ms, {after[0]} | {pages} |")


if __name__ == "__main__":
    main()
