"""Đo phần tìm tài liệu, tách khỏi phần LLM trả lời.

python -m assistant.evals.retrieval

dev.json dùng để chọn mô hình embedding và cách chia đoạn, questions.json chỉ để báo kết quả.
"""

import json
import re
from pathlib import Path

import psycopg

from assistant.search import search
from pipelines.config import connect

FOLDER = Path(__file__).parent


def load(name: str) -> list[dict]:
    return json.loads((FOLDER / name).read_text("utf-8"))


def contains(hit: dict, question: dict) -> bool:
    """Đoạn tìm được phải đúng tài liệu và chứa đủ các cụm từ của đáp án."""
    text = re.sub(r"\s+", " ", hit["text"])
    right_document = hit["document"].startswith(question["document"])
    return right_document and all(part in text for part in question["passage"])


def rank(conn: psycopg.Connection, question: dict, depth: int = 20) -> int | None:
    """Vị trí của đoạn đúng đầu tiên, None nếu không nằm trong ``depth`` đoạn đầu."""
    hits = search(conn, question["question"], depth)
    return next((n for n, hit in enumerate(hits, start=1) if contains(hit, question)), None)


def main() -> None:
    with connect("mart_reader") as conn:
        for name in ("dev", "questions"):
            questions = [q for q in load(f"{name}.json") if q["expect"] == "document"]
            ranks = [rank(conn, question) for question in questions]
            for k in (1, 5):
                found = sum(r is not None and r <= k for r in ranks)
                print(f"{name}: hit@{k} {found}/{len(ranks)}")
            print(f"{name}: MRR {sum(1 / r for r in ranks if r) / len(ranks):.2f}")
            for question, r in zip(questions, ranks, strict=True):
                if r is None or r > 5:
                    print(f"  hạng {r}: {question['question']}")


if __name__ == "__main__":
    main()
