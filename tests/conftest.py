import pytest

from pipelines.config import connect
from pipelines.load import load_prices, load_vehicles, vehicles
from tests.helpers import DIESEL, PETROL, dbt, page, row, save, temporary_warehouse


@pytest.fixture
def warehouse():
    with temporary_warehouse():
        yield


@pytest.fixture(scope="session")
def mart(tmp_path_factory):
    """Kho đã chạy dbt, chỉ để đọc nên các test dùng chung một cái."""
    folder = tmp_path_factory.mktemp("mart")
    html = page(PETROL, row("Xăng E10 RON 95-III", "18.630", "19.000"), DIESEL)
    cars = vehicles()
    with temporary_warehouse():
        with connect() as conn:
            brands = ["Honda", "Hyundai", "Kia", "Mazda", "Peugeot", "Rolls-Royce", "Toyota"]
            load_vehicles(conn, cars[cars["brand"].isin(brands)])
            load_prices(conn, [save(folder, "2026-12-28/060000.html", html)], folder)
        result = dbt(folder, "build")
        assert result.returncode == 0, result.stdout
        with connect("mart_reader") as conn:
            yield conn
