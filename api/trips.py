"""Ghép xe, giá và công thức thành chi phí của một chuyến. API và trợ lý AI cùng gọi hàm này."""

import math

import psycopg

from api.cost import base_rate, trip_cost
from api.data import find_region, find_vehicles, key, latest_prices

# Dùng khi người dùng không nói rõ loại nào, giống mặc định của ứng dụng.
DEFAULT_PRODUCT = {"Xăng": "E5 RON 92-II", "Diesel": "DO 0,05S-II"}


def pick_price(conn: psycopg.Connection, fuel: str, zone: int, product: str | None) -> dict:
    prices = [p for p in latest_prices(conn) if p["zone"] == zone and p["fuel"] == fuel]
    wanted = key(product or "").removeprefix("xang").removeprefix("dau")
    # Chỉ nói "xăng" hoặc "dầu" thì cũng như không chọn loại nào.
    wanted = wanted or key(DEFAULT_PRODUCT[fuel])
    match = [p for p in prices if wanted in key(p["product"])]
    if not match:
        known = ", ".join(p["product"] for p in prices)
        raise LookupError(f"Không có loại “{product}” cho xe chạy {fuel.lower()}. Hiện có: {known}")
    return match[0]


def cost_of_trip(
    conn: psycopg.Connection,
    vehicle: str,
    km: float,
    province: str = "TP. Hồ Chí Minh",
    product: str | None = None,
    fuel: str | None = None,
    **how,
) -> dict:
    """Trả về cả số liệu đầu vào, để câu trả lời nói rõ đã dùng xe nào và giá nào."""
    found = find_vehicles(conn, vehicle, fuel)
    if not found:
        raise LookupError(f"Không tìm thấy xe “{vehicle}”")
    car = found[0]
    rate = base_rate(car, how.get("road", "Hỗn hợp"))
    if rate is None:
        raise LookupError(f"{car['name']} chưa có mức tiêu hao nên chưa tính được")
    region = find_region(conn, province)
    # Tỉnh có cả hai vùng thì tính theo vùng 1 và báo lại.
    price = pick_price(conn, car["fuel"], region["zones"][0], product)
    cost = trip_cost(car["kind"], price["price"], rate, km, **how)
    result = {
        "vehicle": car["name"],
        "vehicle_source": car["source"],
        "published_rate": rate,
        "actual_rate": round(cost["rate"], 2),
        "km": cost["km"],
        "liters": round(cost["liters"], 2),
        "product": price["product"],
        "price": price["price"],
        "price_day": price["day"],
        "province": region["province"],
        "zone": price["zone"],
        # round() của Python đưa 108952,5 về số chẵn 108952, còn ứng dụng hiện 108.953.
        "total": math.floor(cost["total"] + 0.5),
    }
    if len(region["zones"]) > 1:
        result["note"] = f"{region['province']} có cả hai vùng giá, đang tính theo vùng 1"
    return result
