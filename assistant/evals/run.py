"""Chấm trợ lý trên bộ câu hỏi có đáp án.

python -m assistant.evals.run --flow graph              50 câu trong questions.json
python -m assistant.evals.run --flow loop --file dev    36 câu dùng khi sửa prompt

Đáp án về tiền, giá và mức tiêu hao được tính từ kho dữ liệu lúc chấm, nên giá đổi thì vẫn đúng.
"""

import argparse
import json
import re
import statistics
from collections import Counter

import psycopg

from api.data import find_vehicles, latest_prices
from api.trips import cost_of_trip
from assistant import agent, graph
from assistant.agent import Answer
from assistant.checks import numbers
from assistant.evals.retrieval import contains, load
from assistant.search import search
from pipelines.config import ROOT, connect

FLOWS = {"loop": agent.ask, "graph": graph.ask}


def expected_number(conn: psycopg.Connection, question: dict) -> float:
    args = question["args"]
    if question["tool"] == "trip_cost":
        return float(cost_of_trip(conn, **args)["total"])
    if question["tool"] == "find_vehicle":
        # Công cụ làm tròn trước khi đưa cho LLM, nên đáp án cũng làm tròn như vậy.
        digits = 1 if args["field"] == "engine_cc" else 2
        return round(float(find_vehicles(conn, args["query"])[0][args["field"]]), digits)
    wanted = (args["product"], args["zone"])
    return next(p["price"] for p in latest_prices(conn) if (p["product"], p["zone"]) == wanted)


def plain(text: str) -> str:
    """Để so đáp án: "ngày 01 tháng 7 năm 2026" và "01/07/2026" đều thành "1/7/2026"."""
    text = re.sub(r"\b0+(\d)", r"\1", text)
    return re.sub(r"(\d+) tháng (\d+) năm (\d{4})", r"\1/\2/\3", text)


def grade(conn: psycopg.Connection, question: dict, answer: Answer) -> dict:
    """Chấm bằng code. ``stage`` cho biết sai ở bước nào."""
    used = [step.tool for step in answer.steps]
    if question["expect"] == "refuse":
        return {"correct": answer.refused, "stage": "" if answer.refused else "đáng lẽ từ chối"}
    if question["expect"] == "tool":
        chosen = question["tool"] in used
        correct = expected_number(conn, question) in numbers(answer.text)
        stage = "" if correct else "tham số hoặc câu trả lời" if chosen else "chọn công cụ"
        return {"correct": correct and not answer.refused, "stage": stage}
    correct = all(re.search(p, plain(answer.text), re.IGNORECASE) for p in question["answer"])
    correct = correct and not answer.refused
    if correct:
        cited = any(source["title"] and "section" in source for source in answer.sources)
        return {"correct": True, "stage": "" if cited else "đúng nhưng không dẫn nguồn"}
    if "search_documents" not in used:
        return {"correct": False, "stage": "không tìm tài liệu"}
    found = any(contains(hit, question) for hit in search(conn, question["question"]))
    return {"correct": False, "stage": "LLM đọc sai" if found else "tìm không ra đoạn đúng"}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--flow", choices=FLOWS, default="graph")
    parser.add_argument("--file", default="questions", help="questions hoặc dev")
    args = parser.parse_args()

    rows = []
    with connect("mart_reader") as conn:
        for question in load(f"{args.file}.json"):
            answer = FLOWS[args.flow](conn, question["question"])
            row = {"question": question["question"], "expect": question["expect"]}
            row |= grade(conn, question, answer)
            row |= {"answer": answer.text, "seconds": round(answer.seconds, 2)}
            # Sai mà nhận là không biết thì vô hại, sai mà vẫn khẳng định mới nguy hiểm.
            row["misleading"] = not row["correct"] and "không có thông tin" not in answer.text
            row |= {"tokens_in": answer.tokens_in, "tokens_out": answer.tokens_out}
            row["steps"] = [[step.tool, step.arguments] for step in answer.steps]
            rows.append(row)
            if row["stage"]:
                print(
                    f"[{row['stage']}] {row['question']}\n    → {row['answer'][:300]}", flush=True
                )

    out = ROOT / "data" / "evals" / f"{args.file}-{args.flow}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(rows, ensure_ascii=False, indent=1), "utf-8")
    total, right = Counter(r["expect"] for r in rows), Counter()
    right.update(r["expect"] for r in rows if r["correct"])
    seconds = sorted(r["seconds"] for r in rows)
    print(
        f"\nĐúng {sum(right.values())}/{len(rows)}:",
        {k: f"{right[k]}/{n}" for k, n in total.items()},
    )
    print(f"Khẳng định điều sai: {sum(r['misleading'] for r in rows)} câu")
    slow = seconds[int(len(rows) * 0.95)]
    print(f"Thời gian: giữa {statistics.median(seconds):.1f} s, 95% dưới {slow:.1f} s")
    for name in ("tokens_in", "tokens_out"):
        print(f"{name}: trung bình {statistics.mean(r[name] for r in rows):.0f}")


if __name__ == "__main__":
    main()
