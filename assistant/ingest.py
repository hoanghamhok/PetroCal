"""Tải tài liệu trong sources.json, chia đoạn, tạo vector và ghi vào kho dữ liệu.

python -m assistant.ingest
"""

import json
from pathlib import Path

import numpy as np
import psycopg
import requests
from pgvector.psycopg import register_vector

from assistant.documents import Chunk, read
from assistant.llm import embed
from pipelines.config import RAW, ROOT, connect

SOURCES = ROOT / "assistant" / "sources.json"
# Số chiều của bge-m3. Đổi mô hình khác số chiều thì phải xóa hai bảng này rồi nạp lại.
SIZE = 1024
SCHEMA = f"""
CREATE TABLE IF NOT EXISTS rag.document (
  id    text PRIMARY KEY,
  title text NOT NULL,
  url   text NOT NULL,
  date  date NOT NULL
);
CREATE TABLE IF NOT EXISTS rag.chunk (
  document_id text REFERENCES rag.document ON DELETE CASCADE,
  position    int,
  section     text NOT NULL,
  page        int,                     -- null với trang web
  text        text NOT NULL,
  embedding   vector({SIZE}) NOT NULL,
  PRIMARY KEY (document_id, position)
);
"""


def download(source: dict[str, str]) -> Path:
    """Giữ bản gốc trong data/raw/docs. File đã có thì không tải lại."""
    kind = ".pdf" if source["url"].endswith(".pdf") else ".html"
    path = RAW / "docs" / (source["id"] + kind)
    if not path.exists():
        res = requests.get(
            source["url"], headers={"User-Agent": "Mozilla/5.0 PetroCal"}, timeout=60
        )
        res.raise_for_status()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(res.content)
    return path


def store(
    conn: psycopg.Connection, source: dict[str, str], chunks: list[Chunk], vectors: np.ndarray
) -> None:
    """Thay toàn bộ các đoạn của một tài liệu trong một transaction."""
    rows = [
        (source["id"], n, chunk.section, chunk.page, f"{chunk.intro}\n{chunk.text}".strip(), vector)
        for n, (chunk, vector) in enumerate(zip(chunks, vectors, strict=True))
    ]
    with conn.transaction(), conn.cursor() as cur:
        cur.execute("DELETE FROM rag.document WHERE id = %(id)s", source)
        cur.execute(
            "INSERT INTO rag.document VALUES (%(id)s, %(title)s, %(url)s, %(date)s)", source
        )
        cur.executemany("INSERT INTO rag.chunk VALUES (%s, %s, %s, %s, %s, %s)", rows)


def main() -> None:
    with connect() as conn:
        # Mỗi tài liệu là một transaction riêng, xong cái nào tìm được ngay cái đó.
        conn.autocommit = True
        conn.execute(SCHEMA)
        register_vector(conn)
        for source in json.loads(SOURCES.read_text("utf-8")):
            chunks = read(download(source), source["title"])
            # Thêm tên tài liệu và tên mục để đoạn văn đứng một mình vẫn rõ đang nói về gì.
            texts = [f"{source['title']}. {chunk.section}\n{chunk.text}" for chunk in chunks]
            store(conn, source, chunks, embed(texts))
            print(f"{source['id']}: {len(chunks)} đoạn")


if __name__ == "__main__":
    main()
