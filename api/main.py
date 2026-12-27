"""API của PetroCal. Chạy: python -m uvicorn api.main:app --port 8000, tài liệu ở /docs"""

import logging
from collections.abc import Iterator
from datetime import datetime
from threading import BoundedSemaphore
from typing import Annotated, Literal
from zoneinfo import ZoneInfo

import httpx
import numpy as np
import psycopg
from fastapi import Depends, FastAPI, HTTPException, Query
from openai import OpenAIError
from pydantic import BaseModel, Field

from api import data
from api.cost import Road, Traffic
from api.trips import cost_of_trip
from assistant import graph
from ml import registry
from pipelines.config import connect

app = FastAPI(title="PetroCal", description="Xe, giá xăng dầu, chi phí chuyến đi và trợ lý AI.")
log = logging.getLogger("uvicorn.error")

# Một GPU chỉ trả lời được vài câu một lúc. Quá số này thì báo bận thay vì để mọi người cùng chờ.
SLOTS = BoundedSemaphore(2)


def warehouse() -> Iterator[psycopg.Connection]:
    with connect("mart_reader") as conn:
        yield conn


Warehouse = Annotated[psycopg.Connection, Depends(warehouse)]


@app.get("/health")
def health(conn: Warehouse) -> dict[str, str]:
    conn.execute("SELECT 1")
    return {"status": "ok"}


@app.get("/vehicles")
def vehicles(conn: Warehouse, q: Annotated[str, Query(min_length=1, max_length=90)]) -> list[dict]:
    """Tìm xe theo tên, có thể kèm năm: ``air blade 2019``."""
    return data.find_vehicles(conn, q)


@app.get("/prices")
def prices(
    conn: Warehouse,
    fuel: Literal["Xăng", "Diesel"] | None = None,
    province: Annotated[str | None, Query(max_length=40)] = None,
) -> list[dict]:
    """Giá đang áp dụng. Thêm tỉnh để chỉ lấy vùng giá của tỉnh đó."""
    rows = data.latest_prices(conn)
    if province:
        try:
            zones = data.find_region(conn, province)["zones"]
        except LookupError as error:
            raise HTTPException(404, str(error)) from None
        rows = [row for row in rows if row["zone"] in zones]
    return [row for row in rows if fuel in (None, row["fuel"])]


@app.get("/cost")
def cost(
    conn: Warehouse,
    vehicle: Annotated[str, Query(min_length=1, max_length=90)],
    km: Annotated[float, Query(gt=0, le=100_000)],
    province: Annotated[str, Query(max_length=40)] = "TP. Hồ Chí Minh",
    product: Annotated[str | None, Query(max_length=30)] = None,
    round_trip: bool = False,
    road: Road = "Hỗn hợp",
    traffic: Traffic = "Bình thường",
    people: Annotated[int, Query(ge=1, le=60)] = 1,
    load_kg: Annotated[float, Query(ge=0, le=10_000)] = 0,
    air_con: bool = False,
) -> dict:
    """Chi phí nhiên liệu của một chuyến đi."""
    how = {"round_trip": round_trip, "road": road, "traffic": traffic, "people": people}
    try:
        return cost_of_trip(
            conn, vehicle, km, province, product, **how, load_kg=load_kg, air_con=air_con
        )
    except LookupError as error:
        raise HTTPException(404, str(error)) from None


Zone = Annotated[int, Query(ge=1, le=263, description="Mã khu vực taxi của New York")]


@app.get("/predict")
def predict(pickup: Zone, dropoff: Zone, at: datetime) -> dict:
    """Số phút dự đoán của một chuyến taxi, tính theo giờ New York."""
    model = registry.current()
    if not model:
        raise HTTPException(503, "Chưa có mô hình, hãy chạy python -m ml.train")
    local = at.astimezone(ZoneInfo("America/New_York")) if at.tzinfo else at
    minutes = model.minutes(pickup, dropoff, np.datetime64(local.replace(tzinfo=None), "s"))
    return {
        "pickup": model.names[pickup],
        "dropoff": model.names[dropoff],
        "at": f"{local:%Y-%m-%d %H:%M}",
        "minutes": round(minutes, 1),
        "typical_error": model.info["mae"],
        "model": model.info["version"],
    }


class Question(BaseModel):
    question: str = Field(min_length=2, max_length=500)


@app.post("/chat")
def chat(conn: Warehouse, body: Question) -> dict:
    """Hỏi trợ lý AI. Câu trả lời kèm nguồn, hoặc từ chối khi không có thông tin."""
    if not SLOTS.acquire(timeout=30):
        raise HTTPException(503, "Trợ lý đang bận, bạn thử lại sau ít phút")
    try:
        answer = graph.ask(conn, body.question)
    except (httpx.HTTPError, OpenAIError):
        log.exception("Không gọi được mô hình ngôn ngữ")
        raise HTTPException(503, "Trợ lý chưa sẵn sàng") from None
    finally:
        SLOTS.release()
    return {
        "answer": answer.text,
        "refused": answer.refused,
        "sources": answer.sources,
        "tools": [{"name": step.tool, "arguments": step.arguments} for step in answer.steps],
        "seconds": round(answer.seconds, 2),
    }
