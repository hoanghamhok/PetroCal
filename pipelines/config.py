"""Đường dẫn, múi giờ và kết nối dùng chung cho các module Python."""

import os
from pathlib import Path
from zoneinfo import ZoneInfo

import psycopg
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
VN = ZoneInfo("Asia/Ho_Chi_Minh")

load_dotenv(ROOT / ".env")


def connect(role: str = "raw_writer") -> psycopg.Connection:
    """Mở kết nối tới kho dữ liệu bằng một role. Mật khẩu lấy từ <ROLE>_PASSWORD."""
    return psycopg.connect(
        host=os.environ.get("WAREHOUSE_HOST", "127.0.0.1"),
        port=os.environ.get("WAREHOUSE_PORT", "55433"),
        dbname=os.environ.get("WAREHOUSE_DB", "warehouse"),
        user=role,
        password=os.environ[f"{role.upper()}_PASSWORD"],
    )
