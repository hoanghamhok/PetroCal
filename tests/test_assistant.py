"""Kiểm tra phần code quanh LLM bằng LLM giả, nên chạy nhanh và không cần mô hình.

Chất lượng câu trả lời của LLM thật được đo riêng, xem assistant/evals.
"""

import json

import numpy as np
import pytest

from assistant import agent, ingest, search
from assistant.documents import Chunk, TableReader, split
from assistant.documents import Line as TextLine
from assistant.evals.retrieval import load
from assistant.llm import Reply, ToolCall
from assistant.tools import describe, number, run
from pipelines.config import connect


def call(name, **arguments):
    return Reply("", {"role": "assistant"}, [ToolCall("1", name, arguments)])


def say(text):
    return Reply(text, {"role": "assistant", "content": text})


def script(monkeypatch, *replies):
    """LLM giả trả lời lần lượt theo kịch bản và nhớ những gì đã nhận."""
    seen, queue = [], list(replies)

    def chat(messages, **_):
        seen.append(list(messages))
        return queue.pop(0) if len(queue) > 1 else queue[0]

    monkeypatch.setattr(agent, "chat", chat)
    return seen


def test_llm_reads_numbers_computed_by_code(mart, monkeypatch):
    seen = script(monkeypatch, call("trip_cost", vehicle="Air Blade 2019", km=300), say("Xong"))
    answer = agent.ask(mart, "Air Blade 2019 đi 300 km hết bao nhiêu tiền?")
    assert answer.text == "Xong"
    result = json.loads(seen[1][-1]["content"])
    assert result["tổng tiền"] == "106.863 đ"
    assert result["số lít cả chuyến"] == "5,97 lít E5 RON 92-II"
    # Người dùng xem được nguồn của mức tiêu hao và giá.
    assert [source["title"] for source in answer.sources] == [
        "Honda Air Blade JF633 2019",
        "Giá xăng dầu từ 24/12/2026",
    ]


@pytest.mark.parametrize(
    ("name", "arguments", "message"),
    [
        ("trip_cost", {"vehicle": "Air Blade"}, "km"),
        ("trip_cost", {"vehicle": "Air Blade", "km": -1}, "km"),
        ("trip_cost", {"vehicle": "Air Blade", "km": 5, "road": "Đường bay"}, "road"),
        ("find_vehicle", {"query": "Thunderbolt 900"}, "Không tìm thấy xe"),
        ("delete_everything", {}, "Không có công cụ"),
    ],
)
def test_bad_calls_come_back_as_messages(mart, name, arguments, message):
    result = run(mart, name, arguments)
    assert result.failed
    assert message in result.content["lỗi"]


def test_loop_stops_when_the_llm_never_answers(mart, monkeypatch):
    seen = script(monkeypatch, call("fuel_price"))
    answer = agent.ask(mart, "Giá xăng?")
    assert len(seen) == agent.MAX_STEPS
    assert answer.text == agent.REFUSAL


def test_optional_arguments_do_not_mention_null():
    # Mô hình nhỏ hay điền chuỗi "null" khi schema cho phép null.
    assert "anyOf" not in json.dumps(describe())


def test_numbers_use_vietnamese_format():
    assert [number(1234567), number(5.97, 2), number(2.10, 2), number(300.0, 1)] == [
        "1.234.567",
        "5,97",
        "2,1",
        "300",
    ]


def test_table_rows_keep_their_headings():
    rows = [
        ["TT", "Loại xe", "Chu kỳ (tháng)", None],
        ["", None, "Đầu", "Định kỳ"],
        ["1. Ô tô không kinh doanh vận tải", None, None, None],
        ["1.1", "Đến 07 năm", "36", "24"],
        ["1.2", "Trên 07 năm", "", "12"],
    ]
    assert list(TableReader().lines(rows, continued=False)) == [
        "| Ô tô không kinh doanh vận tải; Loại xe: Đến 07 năm; Chu kỳ (tháng) – Đầu: 36; "
        "Chu kỳ (tháng) – Định kỳ: 24",
        "| Ô tô không kinh doanh vận tải; Loại xe: Trên 07 năm; Chu kỳ (tháng) – Định kỳ: 12",
    ]


def test_chunks_never_mix_two_sections():
    lines = [
        TextLine("Điều 1. Phạm vi", 1),
        TextLine("Nội dung một", 1),
        TextLine("Điều 2. Đối tượng", 2),
        TextLine("Nội dung hai", 2),
    ]
    assert list(split(lines, "Thông tư")) == [
        Chunk("Điều 1. Phạm vi", 1, "Nội dung một"),
        Chunk("Điều 2. Đối tượng", 2, "Nội dung hai"),
    ]


def test_each_table_group_is_one_chunk():
    lines = [
        TextLine("| Ô tô; Đến 7 năm: 36", 1, "Ô tô"),
        TextLine("| Ô tô; Trên 7 năm: 12", 1, "Ô tô"),
        TextLine("| Xe máy; Đến 5 năm: 60", 1, "Xe máy"),
        TextLine("Ghi chú", 1),
    ]
    assert [chunk.text.count("\n") + 1 for chunk in split(lines, "Bảng")] == [2, 1, 1]


def test_passages_keep_the_introductions_they_belong_to():
    texts = ["I. Đối với xe cơ giới", "Cải tạo là thay đổi một trong các", "đặc điểm sau:"]
    texts += [f"1. {'x' * 1000}", "2. Kiểu dáng của xe, trừ các", "trường hợp sau:"]
    texts += [f"{letter}) {'y' * 700}" for letter in "ab"] + ["II. Đối với xe máy", "z" * 900]
    chunks = list(split([TextLine(text, 82) for text in texts], "Phụ lục"))
    section = "Cải tạo là thay đổi một trong các đặc điểm sau:"
    clause = "2. Kiểu dáng của xe, trừ các trường hợp sau:"
    assert [(chunk.text[:2], chunk.intro) for chunk in chunks] == [
        ("I.", ""),
        ("2.", section),
        ("b)", f"{section}\n{clause}"),
        ("zz", ""),
    ]


def test_adds_the_words_used_by_the_law():
    assert search.add_formal_terms("Xe máy bao lâu phải đăng kiểm?") == (
        "Xe máy bao lâu phải đăng kiểm? (kiểm định; chu kỳ kiểm định; xe mô tô, xe gắn máy)"
    )
    # Xe máy chuyên dùng là máy xúc, máy ủi, không phải xe máy.
    assert search.add_formal_terms("Tem của xe máy chuyên dùng") == "Tem của xe máy chuyên dùng"


def test_search_returns_the_closest_passage_with_its_page(warehouse, monkeypatch):
    def embed(texts):
        # Vector giả: đếm vài từ khóa. Đủ để kiểm tra phần SQL.
        words = ["tem", "xăng", "khí thải"]
        vectors = np.zeros((len(texts), ingest.SIZE), dtype=np.float32)
        for vector, text in zip(vectors, texts, strict=True):
            vector[: len(words)] = [text.lower().count(word) + 0.01 for word in words]
        return vectors

    monkeypatch.setattr(search, "embed", embed)
    source = {"id": "tt", "title": "Thông tư", "url": "https://example.vn", "date": "2026-06-15"}
    chunks = [Chunk("Điều 1", 3, "Dán tem kiểm định"), Chunk("Điều 2", 9, "Kiểm tra khí thải")]
    with connect() as conn:
        conn.execute(ingest.SCHEMA)
        ingest.register_vector(conn)
        for _ in range(2):  # Nạp lại không được nhân đôi.
            ingest.store(conn, source, chunks, embed([chunk.text for chunk in chunks]))
    with connect("mart_reader") as conn:
        hits = search.search(conn, "Tem dán ở đâu?")
    assert [(hit["section"], hit["page"], hit["title"]) for hit in hits] == [
        ("Điều 1", 3, "Thông tư"),
        ("Điều 2", 9, "Thông tư"),
    ]


def test_question_sets_do_not_overlap():
    """Câu đã dùng để sửa prompt mà lại nằm trong bộ để thi thì điểm thi không còn ý nghĩa."""
    sets = [[q["question"] for q in load(f"{name}.json")] for name in ("dev", "questions", "fresh")]
    assert [len(questions) for questions in sets] == [36, 50, 30]
    assert len({question for questions in sets for question in questions}) == 116
