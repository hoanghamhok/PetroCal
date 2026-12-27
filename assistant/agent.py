"""Vòng lặp tool calling tự viết: LLM chọn công cụ → code chạy → LLM đọc kết quả rồi trả lời."""

import json
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass, field

import psycopg

from assistant.llm import chat
from assistant.tools import describe, run
from pipelines.config import connect

MAX_STEPS = 5
REFUSAL = "Tôi không có thông tin để trả lời câu này."
PROMPT = f"""Bạn là trợ lý của PetroCal, chỉ trả lời về xe, giá xăng dầu, tiền nhiên liệu của
chuyến đi và quy định đăng kiểm ở Việt Nam. Trả lời bằng tiếng Việt, ngắn gọn.

- Luôn gọi công cụ trước khi trả lời. Không dùng trí nhớ và không tự tính toán.
- Câu hỏi về đăng kiểm, kiểm định, tem, giấy tờ xe hoặc điều hành giá: gọi search_documents trước,
  đừng từ chối khi chưa tìm.
- Chép nguyên con số và đơn vị từ kết quả công cụ. Nói rõ tên xe và loại xăng dầu đã dùng để tính.
- Khi dùng search_documents, ghi số của đoạn đã dùng trong ngoặc vuông, ví dụ [2].
- Nếu công cụ báo lỗi, các đoạn tìm được không chứa câu trả lời, hoặc câu hỏi ngoài phạm vi trên,
  chỉ trả lời đúng một câu: {REFUSAL}"""

CALL_FIRST = "Bạn chưa gọi công cụ nào. Hãy gọi công cụ phù hợp rồi mới trả lời."


@dataclass
class Step:
    tool: str
    arguments: dict
    result: dict | list
    failed: bool = False


@dataclass
class Answer:
    text: str
    refused: bool = False
    steps: list[Step] = field(default_factory=list)
    sources: list[dict] = field(default_factory=list)
    tokens_in: int = 0
    tokens_out: int = 0
    seconds: float = 0


def ask(conn: psycopg.Connection, question: str) -> Answer:
    started = time.perf_counter()
    messages = [{"role": "system", "content": PROMPT}, {"role": "user", "content": question}]
    answer = Answer(REFUSAL)
    # Giới hạn số vòng để LLM không gọi công cụ mãi.
    for turn in range(MAX_STEPS):
        reply = chat(messages, tools=describe())
        answer.tokens_in += reply.tokens_in
        answer.tokens_out += reply.tokens_out
        messages.append(reply.message)
        if not reply.calls:
            answer.text = reply.text.strip()
            if turn == 0:
                # LLM hay từ chối câu có đáp án khi chưa hề tra cứu. Ollama không có cách bắt nó
                # gọi công cụ (bỏ qua tool_choice), nên code trả lại một lần.
                messages.append({"role": "user", "content": CALL_FIRST})
                continue
            break
        for call in reply.calls:
            result = run(conn, call.name, call.arguments)
            answer.steps.append(Step(call.name, call.arguments, result.content, result.failed))
            if call.name == "search_documents":
                # LLM tìm lại thì các đoạn mới thay đoạn cũ, vì số [n] được đánh lại từ 1.
                answer.sources = [s for s in answer.sources if "section" not in s]
            answer.sources += result.sources
            text = json.dumps(result.content, ensure_ascii=False)
            messages.append({"role": "tool", "tool_call_id": call.id, "content": text})
    answer.refused = REFUSAL in answer.text
    answer.sources = [] if answer.refused else cited(answer)
    answer.seconds = time.perf_counter() - started
    return answer


def cited(answer: Answer) -> list[dict]:
    """Nguồn của công cụ số liệu, và riêng các đoạn tài liệu được câu trả lời ghi số [n]."""
    kept, number = [], 0
    for source in answer.sources:
        if "section" in source:
            number += 1
            if f"[{number}]" not in answer.text:
                continue
        kept.append(source)
    return kept


def show(ask: Callable[[psycopg.Connection, str], Answer]) -> None:
    """Hỏi một câu từ dòng lệnh rồi in từng bước, câu trả lời và nguồn."""
    with connect("mart_reader") as conn:
        answer = ask(conn, " ".join(sys.argv[1:]))
    for step in answer.steps:
        print(f"→ {step.tool} {json.dumps(step.arguments, ensure_ascii=False)}")
    print(answer.text)
    for source in answer.sources:
        place = [source.get("section"), source.get("page") and f"trang {source['page']}"]
        print("  Nguồn:", ", ".join(filter(None, [source["title"], *place])), source["url"])


if __name__ == "__main__":
    show(ask)
