"""Nạp giá xăng và danh mục xe vào vùng raw của kho dữ liệu.

python -m pipelines.load            nạp mọi file HTML đã lưu (dùng cho backfill) và danh mục xe
python -m pipelines.load <file>...  chỉ nạp các file HTML này
"""

import json
import logging
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd
import psycopg

from pipelines.config import RAW, ROOT, VN, connect
from pipelines.parse import ParseError, parse

COLUMNS = [
    *["id", "kind", "brand", "model", "version", "year", "fuel"],
    *["cc", "tank", "combined", "urban", "extra", "source", "checked"],
]

log = logging.getLogger(__name__)


def load_prices(conn: psycopg.Connection, paths: list[Path], raw: Path = RAW) -> int:
    """Nạp từng file trong một transaction riêng, trả về số dòng mới.

    Chạy lại không sinh dòng trùng vì khóa chính gồm đường dẫn file. File hỏng không chặn
    các file còn lại, nhưng cuối cùng vẫn báo lỗi để không ai bỏ sót.
    """
    added, bad = 0, []
    for path in paths:
        snapshot = path.relative_to(raw).as_posix()
        fetched = datetime.strptime(f"{path.parent.name} {path.stem}", "%Y-%m-%d %H%M%S")
        fetched = fetched.replace(tzinfo=VN)
        try:
            rows = parse(path.read_text("utf-8"), fetched.date())
        except ParseError as error:
            bad.append(f"{snapshot}: {error}")
            continue
        with conn.transaction(), conn.cursor() as cur:
            cur.executemany(
                """INSERT INTO raw.fuel_price (snapshot_id, product, zone, day, price, fetched_at)
                   VALUES (%(snapshot)s, %(product)s, %(zone)s, %(day)s, %(price)s, %(fetched)s)
                   ON CONFLICT DO NOTHING""",
                [row | {"snapshot": snapshot, "fetched": fetched} for row in rows],
            )
            added += cur.rowcount
    log.info("Giá xăng: %d file, thêm %d dòng", len(paths) - len(bad), added)
    if bad:
        raise ParseError("File không đọc được:\n" + "\n".join(bad))
    return added


def vehicles(folder: Path = ROOT / "prisma") -> pd.DataFrame:
    """Ghép ba file JSON của ứng dụng: danh mục gốc, phần bổ sung và xe thêm mới."""

    def read(name: str):
        return json.loads((folder / f"{name}.json").read_text("utf-8"))

    enrichment = read("enrichment")
    frame = pd.DataFrame(read("vehicles") + read("catalog")).set_index("id")
    # update() chỉ ghi đè bằng giá trị khác null, nên không làm mất dữ liệu gốc.
    frame.update(pd.DataFrame(enrichment["updates"]).set_index("id"))
    frame = pd.concat([frame.reset_index(), pd.DataFrame(enrichment["additions"])])
    if not frame["id"].is_unique:
        raise ValueError("Trùng mã xe")
    frame["year"] = frame["year"].astype("Int64")
    return frame[COLUMNS]


def load_vehicles(conn: psycopg.Connection, frame: pd.DataFrame) -> int:
    """Thay toàn bộ bảng trong một transaction: lỗi giữa chừng thì dữ liệu cũ vẫn còn."""
    rows = frame.astype(object).where(frame.notna(), None).itertuples(index=False, name=None)
    with conn.transaction(), conn.cursor() as cur:
        cur.execute("DELETE FROM raw.vehicle")
        with cur.copy(f"COPY raw.vehicle ({', '.join(COLUMNS)}) FROM STDIN") as copy:
            for row in rows:
                copy.write_row(row)
    log.info("Danh mục xe: %d dòng", len(frame))
    return len(frame)


def prepare(conn: psycopg.Connection) -> None:
    """Tạo các bảng raw còn thiếu."""
    with conn.transaction():
        conn.execute((ROOT / "pipelines" / "schema.sql").read_text("utf-8"))


def main(args: list[str]) -> None:
    with connect() as conn:
        prepare(conn)
        if args:
            load_prices(conn, [Path(a).resolve() for a in args])
            return
        load_vehicles(conn, vehicles())
        load_prices(conn, sorted(RAW.glob("webgia/*/*.html")))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    main(sys.argv[1:])
