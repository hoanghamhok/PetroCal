import psycopg
import pytest

from pipelines.config import connect
from pipelines.load import load_prices, load_vehicles, vehicles
from pipelines.parse import ParseError
from tests.test_parse import DIESEL, PETROL, page


def save(raw, name, html):
    path = raw / "webgia" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(html, "utf-8")
    return path


def count(conn, table):
    return conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0]


def test_loading_twice_adds_nothing(warehouse, tmp_path):
    paths = [
        save(tmp_path, "2026-12-28/060000.html", page(PETROL, DIESEL)),
        save(tmp_path, "2026-12-28/180000.html", page(PETROL, DIESEL)),
    ]
    with connect() as conn:
        assert load_prices(conn, paths, tmp_path) == 8
        assert load_prices(conn, paths, tmp_path) == 0
        # Hai lần tải trong ngày đều được giữ, khác với bảng của ứng dụng vốn ghi đè.
        assert count(conn, "raw.fuel_price") == 8


def test_bad_file_is_reported_but_does_not_block_others(warehouse, tmp_path):
    paths = [
        save(tmp_path, "2026-12-27/060000.html", "<p>Lỗi máy chủ</p>"),
        save(tmp_path, "2026-12-28/060000.html", page(PETROL, DIESEL)),
    ]
    with connect() as conn:
        with pytest.raises(ParseError, match="2026-12-27/060000.html"):
            load_prices(conn, paths, tmp_path)
        assert count(conn, "raw.fuel_price") == 4


def test_vehicles_are_replaced_as_one_unit(warehouse):
    frame = vehicles()
    assert len(frame) == 17268
    with connect() as conn:
        load_vehicles(conn, frame.head(50))
        load_vehicles(conn, frame.head(50))
        assert count(conn, "raw.vehicle") == 50
        broken = frame.head(60).copy()
        broken.loc[55, "brand"] = None
        with pytest.raises(psycopg.errors.NotNullViolation):
            load_vehicles(conn, broken)
        # Lỗi ở dòng 55 hủy cả transaction, nên dữ liệu cũ vẫn đủ.
        assert count(conn, "raw.vehicle") == 50
