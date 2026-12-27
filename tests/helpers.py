"""Dữ liệu mẫu và database tạm dùng chung cho các test."""

import os
import subprocess
import sys
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import psycopg
import pytest

from pipelines.config import ROOT, connect
from pipelines.load import prepare


def row(name, zone1="17.900", zone2="18.250", day="24/12/2026"):
    cells = (name, zone1, "▲ 560", zone2, "▲ 570", day)
    return "<tr>" + "".join(f"<td>{c}</td>" for c in cells) + "</tr>"


def page(*rows):
    header = "<tr><th>Mặt hàng</th><th>Vùng 1</th><th>Vùng 2</th><th>Hiệu lực từ</th></tr>"
    return f"<h1>Giá xăng</h1><table>{header}{''.join(rows)}</table>"


PETROL = row("Xăng E5 RON 92-II")
DIESEL = row("Dầu diesel 0,05S-II", "22.350", "22.790")


def save(raw, name, html):
    path = raw / "webgia" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(html, "utf-8")
    return path


@contextmanager
def temporary_warehouse() -> Iterator[None]:
    """Database tạm trên kho dữ liệu, có cùng schema và quyền như thật. Xóa khi xong."""
    host = os.environ.get("WAREHOUSE_HOST", "127.0.0.1")
    port = os.environ.get("WAREHOUSE_PORT", "55433")
    admin = f"host={host} port={port} user=warehouse password={os.environ['WAREHOUSE_PASSWORD']}"
    name = f"test_{uuid.uuid4().hex[:8]}"
    with psycopg.connect(f"{admin} dbname=warehouse", autocommit=True) as server:
        server.execute(f"CREATE DATABASE {name}")
        try:
            with psycopg.connect(f"{admin} dbname={name}", autocommit=True) as conn:
                for script in ("2_schemas.sql", "3_vector.sql"):
                    conn.execute((ROOT / "warehouse/init" / script).read_text("utf-8"))
            with pytest.MonkeyPatch.context() as patch:
                patch.setenv("WAREHOUSE_DB", name)
                with connect("raw_writer") as conn:
                    prepare(conn)
                yield
        finally:
            server.execute(f"DROP DATABASE {name} WITH (FORCE)")


def dbt(tmp_path: Path, *args: str) -> subprocess.CompletedProcess:
    command = [str(Path(sys.executable).with_name("dbt")), "--no-use-colors", *args]
    folders = {"DBT_PROJECT_DIR": ROOT / "warehouse", "DBT_PROFILES_DIR": ROOT / "warehouse"}
    folders |= {"DBT_TARGET_PATH": tmp_path / "target", "DBT_LOG_PATH": tmp_path / "logs"}
    env = os.environ | {key: str(path) for key, path in folders.items()}
    return subprocess.run(command, env=env, capture_output=True, text=True, encoding="utf-8")
