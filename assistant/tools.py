"""Các công cụ LLM được gọi. LLM chỉ chọn công cụ và tham số, còn số liệu do code tính.

Kết quả đã định dạng sẵn theo kiểu Việt Nam để LLM chép lại, không phải tự làm tròn hay đổi đơn vị.
"""

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Literal

import psycopg
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from pydantic.json_schema import SkipJsonSchema

from api.cost import Road, Traffic
from api.data import find_region, find_vehicles, latest_prices
from api.trips import cost_of_trip
from assistant.search import search
from pipelines.fetch import URL as PRICE_URL

Fuel = Literal["Xăng", "Diesel"]
# Tham số bỏ trống được, nhưng schema không ghi "hoặc null" vì mô hình nhỏ hay điền chuỗi "null".
Optional = SkipJsonSchema[None]


class Arguments(BaseModel):
    model_config = ConfigDict(extra="forbid")


class FindVehicle(Arguments):
    """Tra mức tiêu hao công bố và dung tích động cơ của một mẫu xe."""

    query: str = Field(description="Hãng và tên xe, kèm năm nếu có. Ví dụ: Honda Vision 2025")
    fuel: Fuel | Optional = Field(None, description="Chỉ điền khi câu hỏi nói rõ xe máy dầu")


class FuelPrice(Arguments):
    """Xem giá bán xăng dầu hiện tại của một tỉnh."""

    province: str = Field("TP. Hồ Chí Minh", description="Tỉnh hoặc thành phố được hỏi")


class TripCost(Arguments):
    """Tính số lít và số tiền nhiên liệu khi một chiếc xe chạy một quãng đường."""

    vehicle: str = Field(description="Hãng và tên xe, kèm năm nếu có. Ví dụ: Air Blade 2019")
    km: float = Field(gt=0, le=100_000, description="Số km của một chiều")
    round_trip: bool = Field(False, description="true khi câu hỏi nói đi và về, khứ hồi")
    province: str = Field("TP. Hồ Chí Minh", description="Nơi đổ xăng, nếu câu hỏi có nói")
    product: str | Optional = Field(None, description="Loại xăng dầu, nếu câu hỏi có nói")
    fuel: Fuel | Optional = Field(None, description="Chỉ điền khi câu hỏi nói rõ xe máy dầu")
    road: Road = Field("Hỗn hợp", description="Loại đường, nếu câu hỏi có nói")
    traffic: Traffic = Field("Bình thường", description="Mức đông xe, nếu câu hỏi có nói")
    people: int = Field(1, ge=1, le=60, description="Số người trên xe, kể cả người lái")
    load_kg: float = Field(0, ge=0, le=10_000, description="Số kg hàng hóa")
    air_con: bool = Field(False, description="true khi câu hỏi nói có bật điều hòa")


class SearchDocuments(Arguments):
    """Tìm trong Thông tư 30/2026 về đăng kiểm xe và các thông báo điều hành giá xăng dầu."""

    question: str = Field(description="Câu hỏi đầy đủ, giữ nguyên ý của người dùng")


@dataclass
class Result:
    content: dict | list
    sources: list[dict] = field(default_factory=list)
    failed: bool = False
    score: float = 0  # độ gần nghĩa của đoạn tài liệu gần nhất, cao nhất là 1


def number(value: float, digits: int = 0) -> str:
    """1234.5 thành "1.234,5", bỏ số 0 thừa ở cuối."""
    text = f"{value:,.{digits}f}"
    if digits:
        text = text.rstrip("0").rstrip(".")
    return text.translate(str.maketrans(",.", ".,"))


def day(value) -> str:
    return f"{value:%d/%m/%Y}"


def find_vehicle(conn: psycopg.Connection, args: FindVehicle) -> Result:
    # Chỉ đưa một xe. Có thêm các bản khác thì mô hình nhỏ có lúc đọc nhầm sang bản bên cạnh.
    found = find_vehicles(conn, args.query, args.fuel, limit=1)
    if not found:
        raise LookupError(f"Không tìm thấy xe “{args.query}”")
    car = found[0]
    fields = {
        "tiêu hao kết hợp": ("combined_rate", " lít/100 km", 2),
        "tiêu hao trong đô thị": ("urban_rate", " lít/100 km", 2),
        "tiêu hao ngoài đô thị": ("extra_rate", " lít/100 km", 2),
        "dung tích động cơ": ("engine_cc", " cc", 1),
    }
    content = {"xe": car["name"], "nhiên liệu": car["fuel"]} | {
        name: number(car[column], digits) + unit
        for name, (column, unit, digits) in fields.items()
        if car[column] is not None
    }
    return Result(content, [{"title": car["name"], "url": car["source"]}])


def fuel_price(conn: psycopg.Connection, args: FuelPrice) -> Result:
    region = find_region(conn, args.province)
    rows = [row for row in latest_prices(conn) if row["zone"] in region["zones"]]
    content = {
        "nơi bán": region["province"],
        # Ghi "đến nay", nếu không LLM thấy ngày cũ sẽ nói là không có giá hôm nay.
        "áp dụng": f"từ {day(rows[0]['day'])} đến nay",
        "giá mỗi lít": [
            {"loại": row["product"], "nhiên liệu": row["fuel"], "giá": f"{number(row['price'])} đ"}
            | ({"vùng": row["zone"]} if len(region["zones"]) > 1 else {})
            for row in sorted(rows, key=lambda row: row["price"])
        ],
    }
    return Result(content, [price_source(rows[0]["day"])])


def trip_cost(conn: psycopg.Connection, args: TripCost) -> Result:
    trip = cost_of_trip(conn, **args.model_dump())
    content = {
        "xe": trip["vehicle"],
        "quãng đường": f"{number(trip['km'], 1)} km",
        "mức tiêu hao": f"{number(trip['actual_rate'], 2)} lít/100 km",
        # Phải nói rõ là cả chuyến. Chỉ ghi "nhiên liệu" thì LLM có lúc đọc thành "mỗi 100 km".
        "số lít cả chuyến": f"{number(trip['liters'], 2)} lít {trip['product']}",
        "giá": f"{number(trip['price'])} đ/lít ở {trip['province']}, từ {day(trip['price_day'])}",
        "tổng tiền": f"{number(trip['total'])} đ",
    }
    if "note" in trip:
        content["lưu ý"] = trip["note"]
    vehicle = {"title": trip["vehicle"], "url": trip["vehicle_source"]}
    return Result(content, [vehicle, price_source(trip["price_day"])])


def price_source(since) -> dict:
    return {"title": f"Giá xăng dầu từ {day(since)}", "url": PRICE_URL}


def search_documents(conn: psycopg.Connection, args: SearchDocuments) -> Result:
    found = search(conn, args.question)
    content = [
        {"đoạn": n, "nguồn": f"{hit['title']}, {hit['section']}", "nội dung": hit["text"]}
        for n, hit in enumerate(found, start=1)
    ]
    sources = [{k: hit[k] for k in ("title", "url", "section", "page")} for hit in found]
    return Result(content, sources, score=found[0]["score"] if found else 0)


TOOLS: dict[str, tuple[type[Arguments], Callable]] = {
    "find_vehicle": (FindVehicle, find_vehicle),
    "fuel_price": (FuelPrice, fuel_price),
    "trip_cost": (TripCost, trip_cost),
    "search_documents": (SearchDocuments, search_documents),
}


def describe(names: list[str] | None = None) -> list[dict]:
    """Mô tả công cụ theo định dạng của OpenAI, sinh từ chính các lớp tham số ở trên."""
    described = []
    for name in names or TOOLS:
        schema = TOOLS[name][0].model_json_schema()
        text = schema.pop("description")
        described.append(
            {
                "type": "function",
                "function": {"name": name, "description": text, "parameters": schema},
            }
        )
    return described


def run(conn: psycopg.Connection, name: str, arguments: dict) -> Result:
    """Chạy một công cụ. Lỗi được trả lại cho LLM đọc để nó sửa tham số hoặc từ chối trả lời."""
    if name not in TOOLS:
        return Result({"lỗi": f"Không có công cụ {name}"}, failed=True)
    model, function = TOOLS[name]
    try:
        return function(conn, model.model_validate(arguments))
    except ValidationError as error:
        problems = [f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in error.errors()]
        return Result({"lỗi": "Tham số sai. " + "; ".join(problems)}, failed=True)
    except LookupError as error:
        return Result({"lỗi": str(error)}, failed=True)
