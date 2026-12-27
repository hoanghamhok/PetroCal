"""Chi phí một chuyến đi, cùng công thức với calculate() trong lib/calc.ts.

tests/cost_cases.json là đáp án chung: test Python và test TypeScript đều phải cho ra đúng các số
trong đó, nên sửa công thức ở một bên mà quên bên kia thì test sẽ báo.
"""

from typing import Literal

Traffic = Literal["Thông thoáng", "Bình thường", "Đông xe", "Ùn tắc", "Ùn tắc nghiêm trọng"]
Road = Literal["Hỗn hợp", "Nội đô", "Ngoại thành", "Quốc lộ", "Cao tốc", "Nông thôn", "Đèo núi"]

TRAFFIC = {
    "bike": dict(zip(Traffic.__args__, [0.97, 1, 1.08, 1.17, 1.29], strict=True)),
    "car": dict(zip(Traffic.__args__, [0.96, 1, 1.1, 1.23, 1.4], strict=True)),
}
SLOPE = {"bike": 1.16, "car": 1.19}
PER_KG = {"bike": 0.0008, "car": 0.0003}


def base_rate(vehicle: dict, road: Road = "Hỗn hợp") -> float | None:
    """Mức tiêu hao công bố (lít/100 km) hợp với loại đường, nếu có."""
    if road == "Nội đô":
        rate = vehicle["urban_rate"]
    elif road in ("Ngoại thành", "Quốc lộ", "Cao tốc"):
        rate = vehicle["extra_rate"]
    else:
        rate = None
    return rate if rate is not None else vehicle["combined_rate"]


def trip_cost(
    kind: str,
    price: float,
    base: float,
    km: float,
    round_trip: bool = False,
    road: Road = "Hỗn hợp",
    traffic: Traffic = "Bình thường",
    people: int = 1,
    load_kg: float = 0,
    air_con: bool = False,
) -> dict[str, float]:
    extra_kg = (people - 1) * 60 + load_kg
    rate = (
        base
        * TRAFFIC[kind][traffic]
        * (SLOPE[kind] if road == "Đèo núi" else 1)
        * (1 + min(0.25, extra_kg * PER_KG[kind]))
        * (1.06 if kind == "car" and air_con else 1)
    )
    distance = km * (2 if round_trip else 1)
    liters = distance * rate / 100
    return {"km": distance, "rate": rate, "liters": liters, "total": liters * price}
