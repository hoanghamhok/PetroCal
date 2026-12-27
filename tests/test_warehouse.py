"""Chạy dbt thật trên database tạm: từ bảng raw tới marts."""

import os
import subprocess
import sys
from datetime import date
from pathlib import Path

import psycopg
import pytest

from pipelines.config import ROOT, connect
from pipelines.load import load_prices, load_vehicles, vehicles
from tests.test_load import save
from tests.test_parse import page, row


def dbt(tmp_path: Path, *args: str) -> subprocess.CompletedProcess:
    command = [str(Path(sys.executable).with_name("dbt")), "--no-use-colors", *args]
    folders = {"DBT_PROJECT_DIR": ROOT / "warehouse", "DBT_PROFILES_DIR": ROOT / "warehouse"}
    folders |= {"DBT_TARGET_PATH": tmp_path / "target", "DBT_LOG_PATH": tmp_path / "logs"}
    env = os.environ | {key: str(path) for key, path in folders.items()}
    return subprocess.run(command, env=env, capture_output=True, text=True, encoding="utf-8")


def period(day, petrol, diesel="22.350"):
    rows = row("Xăng E5 RON 92-II", petrol, "19.500"), row("Dầu diesel 0,05S-II", diesel, "22.790")
    return page(*rows).replace("24/12/2026", day)


@pytest.fixture
def loaded(warehouse, tmp_path):
    raw = tmp_path / "raw"
    paths = [
        save(raw, "2026-12-18/160000.html", period("17/12/2026", "17.340")),
        save(raw, "2026-12-24/160000.html", period("24/12/2026", "17.800")),
        # Trang sửa lại giá sau hai giờ. Bản mới hơn phải thắng.
        save(raw, "2026-12-24/180000.html", period("24/12/2026", "17.900")),
    ]
    with connect() as conn:
        load_vehicles(conn, vehicles().head(200))
        load_prices(conn, paths, raw)


def test_marts_keep_latest_price_and_track_changes(loaded, tmp_path):
    result = dbt(tmp_path, "build")
    assert result.returncode == 0, result.stdout
    # Ứng dụng đọc bằng role chỉ có quyền xem marts.
    with connect("mart_reader") as conn:
        rows = conn.execute(
            """SELECT day, price, change, valid_until FROM marts.fact_fuel_price
               WHERE product = 'E5 RON 92-II' AND zone = 1 ORDER BY day"""
        ).fetchall()
        assert rows == [
            (date(2026, 12, 17), 17340, None, date(2026, 12, 24)),
            (date(2026, 12, 24), 17900, 560, None),
        ]
        assert conn.execute("SELECT count(*) FROM marts.dim_vehicle").fetchone() == (200,)
        provinces = conn.execute("SELECT provinces FROM marts.dim_region ORDER BY zone").fetchall()
        assert "Hà Nội" in provinces[0][0] and "Hà Nội" not in provinces[1][0]
        # Đà Nẵng có cả hai vùng giá.
        assert all("Đà Nẵng" in names for (names,) in provinces)


def test_bad_data_stops_the_build(loaded, tmp_path):
    with connect() as conn:
        conn.execute("UPDATE raw.fuel_price SET price = price * 2 WHERE day = '2026-12-24'")
    result = dbt(tmp_path, "build")
    assert result.returncode != 0
    assert "fuel_price_is_reasonable" in result.stdout


@pytest.mark.parametrize(
    ("role", "query"),
    [
        ("mart_reader", "SELECT * FROM raw.fuel_price"),
        ("mart_reader", "CREATE TABLE marts.x (id int)"),
        ("dbt_runner", "DELETE FROM raw.fuel_price"),
        ("raw_writer", "CREATE TABLE marts.x (id int)"),
    ],
)
def test_roles_cannot_do_more_than_their_job(warehouse, role, query):
    with connect(role) as conn, pytest.raises(psycopg.errors.InsufficientPrivilege):
        conn.execute(query)
