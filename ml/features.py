"""Đặc trưng của một chuyến đi, chỉ gồm những gì biết được trước khi xe chạy.

Huấn luyện và API dùng chung file này, nên mô hình luôn nhận đúng thứ nó đã học.
"""

import numpy as np

NAMES = ["pickup_zone", "dropoff_zone", "hour", "weekday", "km"]
NAMES += ["pickup_x", "pickup_y", "dropoff_x", "dropoff_y"]
# "c" là mã khu vực, không có thứ tự lớn bé. "q" là số đo.
TYPES = ["c", "c"] + ["q"] * 7
PICKUP, DROPOFF, HOUR, WEEKDAY, KM = range(5)


def build(pickup, dropoff, at, centers: np.ndarray) -> np.ndarray:
    """``at`` là giờ đón ở New York. ``centers[mã khu]`` là tâm khu vực, tính bằng km."""
    pickup, dropoff, at = np.broadcast_arrays(np.atleast_1d(pickup), dropoff, at)
    at = at.astype("datetime64[s]")
    day = at.astype("datetime64[D]")
    hour = (at - day).astype(float) / 3600
    weekday = (day.astype(int) + 3) % 7  # 0 là thứ Hai
    start, end = centers[pickup], centers[dropoff]
    km = np.hypot(*(end - start).T)
    columns = [pickup, dropoff, hour, weekday, km, *start.T, *end.T]
    return np.column_stack(columns).astype(np.float32)
