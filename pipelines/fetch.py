"""Tải bảng giá xăng dầu của WebGia và lưu nguyên HTML.

Lưu bản gốc để khi đổi parser hoặc phát hiện lỗi thì đọc lại được, vì trang chỉ hiện giá mới nhất.
"""

import logging
from datetime import datetime
from pathlib import Path

import requests

from pipelines.config import RAW, VN

URL = "https://webgia.tv/xang-dau"
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; fuel-price-pipeline/1.0)"}

log = logging.getLogger(__name__)


def fetch(raw: Path = RAW) -> Path:
    # Tối đa 5 giây để kết nối và 20 giây chờ dữ liệu, tránh treo cả pipeline.
    res = requests.get(URL, headers=HEADERS, timeout=(5, 20))
    res.raise_for_status()
    now = datetime.now(VN)
    path = raw / "webgia" / f"{now:%Y-%m-%d}" / f"{now:%H%M%S}.html"
    path.parent.mkdir(parents=True, exist_ok=True)
    # Ghi ra file tạm rồi đổi tên, nên không bao giờ có file HTML dở dang.
    temp = path.with_suffix(".tmp")
    temp.write_bytes(res.content)
    temp.replace(path)
    log.info("Đã lưu %s (%d byte)", path, len(res.content))
    return path


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    fetch()
