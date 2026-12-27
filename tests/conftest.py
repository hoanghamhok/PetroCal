import os
import uuid

import psycopg
import pytest

from pipelines.config import ROOT, connect
from pipelines.load import prepare


@pytest.fixture
def warehouse(monkeypatch):
    """Database tạm trên kho dữ liệu, có cùng schema và quyền như thật. Xóa sau mỗi test."""
    host = os.environ.get("WAREHOUSE_HOST", "127.0.0.1")
    port = os.environ.get("WAREHOUSE_PORT", "55433")
    admin = f"host={host} port={port} user=warehouse password={os.environ['WAREHOUSE_PASSWORD']}"
    name = f"test_{uuid.uuid4().hex[:8]}"
    with psycopg.connect(f"{admin} dbname=warehouse", autocommit=True) as server:
        server.execute(f"CREATE DATABASE {name}")
        try:
            with psycopg.connect(f"{admin} dbname={name}", autocommit=True) as conn:
                conn.execute((ROOT / "warehouse/init/2_schemas.sql").read_text("utf-8"))
            monkeypatch.setenv("WAREHOUSE_DB", name)
            with connect("raw_writer") as conn:
                prepare(conn)
            yield name
        finally:
            server.execute(f"DROP DATABASE {name} WITH (FORCE)")
