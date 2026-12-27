"""Gọi API thật trên database tạm đã chạy dbt."""

import httpx
import pytest
from fastapi.testclient import TestClient

from api.data import key
from api.main import app, graph, registry
from assistant.agent import Answer, Step
from pipelines.config import connect


@pytest.fixture
def client(mart):
    return TestClient(app)


def names(client, query):
    return [car["name"] for car in client.get("/vehicles", params={"q": query}).json()]


@pytest.mark.parametrize(
    "query", ["air blade 2019", "AIRBLADE 2019", "ab 2019", "Honda Air Blade 2019"]
)
def test_finds_a_vehicle_however_it_is_typed(client, query):
    assert names(client, query)[0] == "Honda Air Blade JF633 2019"


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("Honda SH", "Honda SH 1"),  # không phải SCOOPY FASHION, Shadow hay SH Mode
        ("Honda SH Mode", "Honda SH Mode"),
        ("Toyota Innova", "Toyota Innova E"),
        ("Innova Cross", "Toyota Innova Cross"),
        ("Mazda CX3", "Mazda CX-3 "),
        ("Vision đặc biệt 2025", "Honda Vision Đặc biệt 2025"),
        # Các xe này chưa có mức tiêu hao, nhưng không được đổi sang xe khác.
        ("Carnival", "Kia Carnival"),  # có Honda Monkey bản Carnival
        ("Honda Win", "Honda Win"),  # có Africa Twin
    ],
)
def test_does_not_mix_up_similar_names(client, query, expected):
    assert names(client, query)[0].startswith(expected)


def test_does_not_look_inside_a_word(client):
    # "Africa Twin CRF1100" chứa cả "win" lẫn "100".
    assert names(client, "Honda Win 100") == []


def test_a_model_named_like_a_year_is_not_a_year(client):
    assert all(name.startswith("Peugeot 2008 ") for name in names(client, "Peugeot 2008"))


def test_python_and_sql_build_the_same_search_key(client):
    with connect("mart_reader") as conn:
        rows = conn.execute("SELECT name, search_key, name_words FROM marts.dim_vehicle").fetchall()
    assert len(rows) > 1000
    assert [row for row in rows if not key(row[0]) == row[1] == row[2].replace(" ", "")] == []


def test_prices_of_a_province(client):
    assert client.get("/health").json() == {"status": "ok"}
    rows = client.get("/prices", params={"province": "Nghệ An", "fuel": "Xăng"}).json()
    assert [(r["product"], r["zone"], r["price"]) for r in rows] == [
        ("E10 RON 95-III", 2, 19000),
        ("E5 RON 92-II", 2, 18250),
    ]


def test_cost_of_a_trip(client):
    trip = client.get("/cost", params={"vehicle": "Air Blade 2019", "km": 300}).json()
    assert (trip["liters"], trip["price"], trip["total"]) == (5.97, 17900, 106863)
    # Đi về, chọn loại xăng và đổ ở vùng 2.
    how = {"round_trip": True, "product": "xăng E10", "province": "nghe an"}
    trip = client.get("/cost", params={"vehicle": "Air Blade 2019", "km": 150, **how}).json()
    assert (trip["km"], trip["product"], trip["zone"], trip["total"]) == (
        300,
        "E10 RON 95-III",
        2,
        113430,
    )


def test_just_saying_petrol_means_the_usual_one(client):
    trip = client.get("/cost", params={"vehicle": "Air Blade 2019", "km": 1, "product": "xăng"})
    assert trip.json()["product"] == "E5 RON 92-II"


@pytest.mark.parametrize(
    ("path", "params", "status", "message"),
    [
        ("/cost", {"vehicle": "Thunderbolt 900", "km": 10}, 404, "Không tìm thấy xe"),
        ("/cost", {"vehicle": "Rolls-Royce Phantom", "km": 10}, 404, "chưa có mức tiêu hao"),
        ("/cost", {"vehicle": "Air Blade", "km": 10, "product": "A83"}, 404, "Hiện có: E10"),
        ("/cost", {"vehicle": "Air Blade", "km": -5}, 422, "greater than 0"),
        ("/prices", {"province": "Tokyo"}, 404, "Không có tỉnh"),
    ],
)
def test_explains_why_it_cannot_answer(client, path, params, status, message):
    res = client.get(path, params=params)
    assert res.status_code == status
    assert message in str(res.json()["detail"])


def test_chat_returns_the_answer_with_its_sources(client, monkeypatch):
    source = {"title": "Thông tư 30", "url": "https://example.vn", "section": "Điều 5", "page": 6}
    steps = [Step("search_documents", {"question": "Tem?"}, [])]
    answer = Answer("Dán ở kính.", steps=steps, sources=[source], seconds=1.234)
    monkeypatch.setattr(graph, "ask", lambda conn, question: answer)
    assert client.post("/chat", json={"question": "Tem dán ở đâu?"}).json() == {
        "answer": "Dán ở kính.",
        "refused": False,
        "sources": [source],
        "tools": [{"name": "search_documents", "arguments": {"question": "Tem?"}}],
        "seconds": 1.23,
    }
    assert client.post("/chat", json={"question": "?" * 501}).status_code == 422


def test_chat_says_so_when_the_model_is_down(client, monkeypatch):
    def fail(*_):
        raise httpx.ConnectError("refused")

    monkeypatch.setattr(graph, "ask", fail)
    # Lỗi nhiều lần cũng không được giữ mất chỗ của người hỏi sau.
    for _ in range(3):
        res = client.post("/chat", json={"question": "Giá xăng?"})
        assert (res.status_code, res.json()["detail"]) == (503, "Trợ lý chưa sẵn sàng")


def test_predict_uses_new_york_time(client, monkeypatch):
    class Model:
        names = {161: "Midtown Center, Manhattan", 132: "JFK Airport, Queens"}
        info = {"version": "v1", "mae": 3.5}

        def minutes(self, pickup, dropoff, at):
            return 48.26 if str(at) == "2026-10-15T17:30:00" else 0

    monkeypatch.setattr(registry, "current", Model)
    query = {"pickup": 161, "dropoff": 132}
    expected = {
        "pickup": "Midtown Center, Manhattan",
        "dropoff": "JFK Airport, Queens",
        "at": "2026-10-15 17:30",
        "minutes": 48.3,
        "typical_error": 3.5,
        "model": "v1",
    }
    assert client.get("/predict", params=query | {"at": "2026-10-15T17:30"}).json() == expected
    assert client.get("/predict", params=query | {"at": "2026-10-15T21:30Z"}).json() == expected
    assert (
        client.get("/predict", params=query | {"pickup": 264, "at": "2026-10-15"}).status_code
        == 422
    )


def test_predict_without_a_model(client, monkeypatch):
    monkeypatch.setattr(registry, "current", lambda: None)
    query = {"pickup": 161, "dropoff": 132, "at": "2026-10-15T17:30"}
    assert client.get("/predict", params=query).status_code == 503
