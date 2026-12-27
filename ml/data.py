"""Đọc chuyến taxi do Spark đã làm sạch và bản đồ khu vực của New York."""

import csv
import io
import zipfile

import numpy as np
import pyarrow.dataset as ds
import shapefile

from ml.features import build
from pipelines.config import ROOT

LAKE = ROOT / "data" / "lake" / "trips"
NYC = ROOT / "data" / "raw" / "nyc"
KM_PER_FOOT = 0.0003048


def read_centers() -> np.ndarray:
    """Tâm của từng khu vực, tính bằng km. Bản đồ dùng hệ tọa độ phẳng nên đo thẳng được."""
    centers = np.full((266, 2), np.nan)
    with zipfile.ZipFile(NYC / "taxi_zones.zip") as files:
        parts = {
            end: io.BytesIO(files.read(f"taxi_zones/taxi_zones.{end}")) for end in ("shp", "dbf")
        }
    for shape in shapefile.Reader(**parts).iterShapeRecords():
        points = np.array(shape.shape.points)
        # Giữa khung bao của khu vực. Đủ tốt vì chỉ dùng để ước lượng khoảng cách.
        centers[shape.record["LocationID"]] = (points.min(axis=0) + points.max(axis=0)) / 2
    return centers * KM_PER_FOOT


def read_names() -> dict[int, str]:
    with (NYC / "taxi_zone_lookup.csv").open(encoding="utf-8") as file:
        return {
            int(row["LocationID"]): f"{row['Zone']}, {row['Borough']}"
            for row in csv.DictReader(file)
        }


def months() -> list[str]:
    return sorted(path.name.removeprefix("month=") for path in LAKE.glob("month=*"))


def read_trips(month: str, centers: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Đặc trưng và số phút của mọi chuyến trong một tháng."""
    columns = ["pickup_zone", "dropoff_zone", "pickup_at", "minutes"]
    table = ds.dataset(LAKE / f"month={month}").to_table(columns=columns)
    pickup, dropoff, at, minutes = (table[name].to_numpy() for name in columns)
    return build(pickup, dropoff, at, centers), minutes.astype(np.float32)
